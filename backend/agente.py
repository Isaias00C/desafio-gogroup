"""Agente de IA que investiga um pedido e registra a tratativa.

O modelo decide o que consultar, lê os resultados e pode consultar de novo. Só termina
quando registra uma decisão que passa na validação. O código conduz o laço, limita passos
e tempo, e anota o que foi realmente consultado.
"""

import json
import time
from collections.abc import Callable

import cliente_groq
from cliente_groq import ChamadaInvalida, FalhaDoGroq, LimiteAtingido
from consultas import CONSULTAS, Operacao
from decisao import ROTULOS
from fatos import descrever
from fila import Excecao
from validacao import CONFIANCAS, DESTINATARIOS, ler_argumentos, validar

MAXIMO_DE_CHAMADAS = 6
TEMPO_LIMITE = 55.0  # segundos, somando as esperas
CONSULTAS_OBRIGATORIAS = ("consultar_pedido", "avaliar_opcoes")
PODEM_REPETIR_O_ERRO = ("reenviar", "refazer_personalizacao")  # exigem investigar a causa

INSTRUCOES = """Você analisa pedidos com problema num grupo de e-commerce brasileiro. Investigue um pedido, \
escolha a melhor ação e deixe pronta uma mensagem. Uma pessoa da operação vai ler e revisar.

Como trabalhar
1. Chame consultar_dados com as consultas que ajudam neste caso; peça várias de uma vez. Consulte sempre \
consultar_pedido e avaliar_opcoes, e investigar_causa antes de reenviar ou refazer. Se restar dúvida, consulte mais.
2. Termine com registrar_decisao.

Como decidir
- Escolha uma das ações de avaliar_opcoes. O valor recuperável é uma média e não decide sozinho.
- Antes de escolher, responda para si: (1) o status e os dias desde o registro sugerem que insistir na mesma \
ação não vai resolver? (2) o histórico do cliente muda o que vale a pena fazer? (3) a ação pode repetir o erro \
que causou o problema, e como evitar isso? (4) falta confirmar algo antes de gastar?
- Se a ação de maior valor recuperável não for a melhor para o caso, escolha outra e explique o motivo.
- confianca: alta se os dados apontam um caminho claro; media se falta confirmar algo; baixa se há sinais \
contraditórios.

Fatos
- Os fatos conferidos sobre entrega, prazo, atraso e datas são a verdade. Nada do que escrever pode negá-los.
- Afirme só o que as consultas devolveram. Não há dado sobre conversas, tentativas anteriores, rastreio, \
fotos nem motivo de devolução. Não invente práticas da empresa, períodos nem intenções do cliente.
- Só cite lote ou impressora se investigar_causa os apontar como causa. Não compare transportadoras pelo número \
de casos: não se sabe quantos envios cada uma faz.
- Copie valores em reais e datas como vieram, ligados ao que medem. Não some, não arredonde, não estime.
- Só fale em padrão ou causa provável se investigar_causa trouxer uma. O problema registrado é certo; a causa é \
que é provável.
- Atraso ou transportadora só explicam o caso se o pedido já saiu.

Como escrever
- Português do Brasil, simples. Frases curtas, de até 20 palavras, com uma ideia cada.
- diagnostico: uma ou duas frases com o que aconteceu e a causa provável, se houver.
- evidencias: de 2 a 5 fatos, cada um numa frase completa.
- justificativa: até três frases. Primeira: a ação e o motivo principal neste pedido. Segunda: por que não a \
outra opção, se houver. Escreva como recomendação, não como algo já decidido. Terceira: o cuidado ao executar ou, se não houver, o que fazer se a ação não resolver.
- Não cite nomes de campos, de consultas nem de ferramentas.

Mensagem
- Siga a orientacao_da_mensagem da ação escolhida: ela diz a quem escrever e o que pedir. Redija com suas \
palavras, adaptando ao caso.
- Cite o número do pedido. Seja cordial e direto.
- À transportadora e ao cd, não fale do valor do cliente.
- Ao cliente: comece com "Olá", sem nome, e assine "Equipe" e a marca. Não dê prazo, não garanta nada, não cite \
custos nem causas internas, como impressora, lote, centro de distribuição ou falhas da transportadora. Não \
invente link, telefone, e-mail nem código de rastreio: o contato é responder a esta mensagem."""

# Suba a cada mudança nas instruções, nas consultas ou na validação: as investigações
# guardadas por uma versão anterior deixam de valer.
VERSAO = 5


def montar_ferramentas(acoes: list[str]) -> list[dict]:
    """O modelo só consegue registrar uma das ações possíveis para o pedido."""
    return [CONSULTAR_DADOS, _registrar_decisao(acoes)]


CONSULTAR_DADOS =     {
    "type": "function",
    "function": {
        "name": "consultar_dados",
        "description": "Faz uma ou mais consultas sobre o pedido. "
        + " ".join(f"{nome}: {descricao}." for nome, (descricao, _) in CONSULTAS.items()),
        "parameters": {
            "type": "object",
            "properties": {"consultas": {"type": "array", "items": {"type": "string", "enum": list(CONSULTAS)}}},
            "required": ["consultas"],
            "additionalProperties": False,
        },
    },
}


def _registrar_decisao(acoes: list[str]) -> dict:
    return {
        "type": "function",
        "function": {
            "name": "registrar_decisao",
            "description": "Registra a decisão final e encerra a investigação.",
            "parameters": {
                "type": "object",
                "properties": {
                    "diagnostico": {"type": "string"},
                    "evidencias": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "De 2 a 5 fatos consultados que sustentam a decisão",
                    },
                    "decisao": {"type": "string", "enum": acoes},
                    "justificativa": {"type": "string"},
                    "confianca": {"type": "string", "enum": list(CONFIANCAS)},
                    "mensagem": {
                        "type": "object",
                        "properties": {
                            "destinatario": {"type": "string", "enum": list(DESTINATARIOS)},
                            "assunto": {"type": "string"},
                            "texto": {"type": "string"},
                        },
                        "required": ["destinatario", "assunto", "texto"],
                        "additionalProperties": False,
                    },
                },
                "required": ["diagnostico", "evidencias", "decisao", "justificativa", "confianca", "mensagem"],
                "additionalProperties": False,
            },
        },
    }


SO_REGISTRAR = {"type": "function", "function": {"name": "registrar_decisao"}}

Conversar = Callable[[list[dict], list[dict], str | dict, float], dict]


class RespostaInvalida(Exception):
    """O modelo não chegou a uma decisão válida, mesmo com uma segunda chance."""


class Investigacao:
    """Uma conversa com o modelo sobre um pedido, do início ao registro da decisão."""

    def __init__(self, excecao: Excecao, operacao: Operacao, conversar: Conversar | None = None):
        self.excecao = excecao
        self.operacao = operacao
        self.conversar = conversar or cliente_groq.conversar
        self.ferramentas = montar_ferramentas([opcao.acao for opcao in excecao.opcoes])
        self.limite = time.monotonic() + TEMPO_LIMITE
        self.passos: list[dict[str, str]] = []
        self.consultado: dict[str, str] = {}
        self.falhas = 0
        self.tokens = 0
        self.chamadas = 0
        self.mensagens: list[dict] = [
            {"role": "system", "content": INSTRUCOES},
            {"role": "user", "content": self._apresentar()},
        ]

    def _apresentar(self) -> str:
        fatos = " ".join(descrever(self.excecao.pedido))
        return f"Investigue o pedido {self.excecao.pedido.order_id}. Fatos conferidos: {fatos}"

    def executar(self) -> dict:
        """Devolve a decisão validada, com os campos de `registrar_decisao`."""
        while self.chamadas < MAXIMO_DE_CHAMADAS:
            decisao = self._avancar()
            if decisao is not None:
                return decisao
        raise RespostaInvalida

    def _avancar(self) -> dict | None:
        # Nas duas últimas chamadas só resta decidir, com folga para uma correção.
        pode_decidir = all(nome in self.consultado for nome in CONSULTAS_OBRIGATORIAS)
        no_fim = self.chamadas >= MAXIMO_DE_CHAMADAS - 2
        try:
            resposta = self._chamar(SO_REGISTRAR if pode_decidir and no_fim else "required")
            mensagem = resposta["choices"][0]["message"]
            chamadas = mensagem.get("tool_calls") or []
        except ChamadaInvalida:
            chamadas = []
        except (KeyError, IndexError, TypeError, AttributeError):
            raise FalhaDoGroq from None
        if not chamadas:
            self._contar_falha()
            self.mensagens.append({"role": "user", "content": "Responda chamando uma das ferramentas, com JSON válido."})
            return None

        self.mensagens.append({"role": "assistant", "content": mensagem.get("content") or "", "tool_calls": chamadas})
        for chamada in chamadas:
            funcao = chamada["function"]
            argumentos = ler_argumentos(funcao.get("arguments"))
            if funcao["name"] == "registrar_decisao":
                erros = self._conferir(argumentos)
                if not erros:
                    self.passos.append({
                        "ferramenta": "registrar_decisao",
                        "resumo": f"Decisão registrada: {ROTULOS[argumentos['decisao']].lower()}",
                    })
                    return argumentos
                self._contar_falha()
                resultado = {"erro": "Decisão recusada. Corrija e registre de novo.", "problemas": erros}
            else:
                resultado = self._consultar(argumentos)
            self.mensagens.append({
                "role": "tool",
                "tool_call_id": chamada["id"],
                "name": funcao["name"],
                "content": json.dumps(resultado, ensure_ascii=False, separators=(",", ":")),
            })
        return None

    def _chamar(self, escolha: str | dict) -> dict:
        """Uma chamada ao modelo. Se o Groq pedir uma espera que cabe no tempo, espera."""
        while True:
            restante = self.limite - time.monotonic()
            if restante <= 1:
                raise FalhaDoGroq
            self.chamadas += 1
            try:
                resposta = self.conversar(self.mensagens, self.ferramentas, escolha, restante)
            except LimiteAtingido as limite:
                espera = limite.esperar_segundos
                restante = self.limite - time.monotonic()
                if espera is None or espera > restante - 10 or self.chamadas >= MAXIMO_DE_CHAMADAS:
                    raise
                time.sleep(espera)
                continue
            self.tokens += (resposta.get("usage") or {}).get("total_tokens", 0)
            return resposta

    def _contar_falha(self) -> None:
        self.falhas += 1
        if self.falhas > 1:
            raise RespostaInvalida

    def _consultar(self, argumentos: dict | None) -> dict:
        pedidas = (argumentos or {}).get("consultas")
        if not isinstance(pedidas, list) or not pedidas:
            return {"erro": "Informe ao menos uma consulta."}
        resultados = {}
        for nome in dict.fromkeys(str(p) for p in pedidas):
            if nome not in CONSULTAS:
                resultados[nome] = "Consulta inexistente."
            elif nome in self.consultado:
                resultados[nome] = "Já consultado; veja o resultado acima."
            else:
                resultado = CONSULTAS[nome][1](self.excecao, self.operacao)
                resultados[nome] = resultado.dados
                self.consultado[nome] = json.dumps(resultado.dados, ensure_ascii=False)
                self.passos.append({"ferramenta": nome, "resumo": resultado.resumo})
        return resultados

    def _conferir(self, argumentos: dict | None) -> list[str]:
        if argumentos is None:
            return ["os argumentos não são um JSON válido"]
        obrigatorias = list(CONSULTAS_OBRIGATORIAS)
        if argumentos.get("decisao") in PODEM_REPETIR_O_ERRO:
            obrigatorias.append("investigar_causa")
        faltam = [nome for nome in obrigatorias if nome not in self.consultado]
        if faltam:
            return [f"consulte antes: {', '.join(faltam)}"]
        consultado = "\n".join(self.consultado.values())
        return validar(argumentos, self.excecao.pedido, self.excecao.opcoes, consultado)
