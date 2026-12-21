"""A IA executa um caso que a regra já liberou: escreve e manda o e-mail, ou passa para uma pessoa.

Uma chamada por caso, com os fatos no pedido e ferramenta obrigatória, mais uma segunda chance
se o texto não passar na conferência. A ação e o destinatário vêm da regra: a IA não os muda.
"""

from dataclasses import dataclass

from agente.provedores import ChamadaInvalida, FalhaDoModelo
from agente.consultas import O_QUE_E, orientar_mensagem
from agente.fatos import contradicoes, descrever
from agente.laco import Conversar, RespostaInvalida
from agente.validacao import DESTINATARIOS, ler_argumentos, validar_email
from services.causas import alerta_do_pedido
from services.decisao import ROTULOS
from services.pedidos import Pedido
from utils import rotulos

VERSAO = 2  # suba a cada mudança nas instruções ou na conferência: o que foi guardado deixa de valer
TENTATIVAS = 2
TAMANHO_DO_MOTIVO = 300
NAO_PASSOU = "O e-mail escrito pela IA não passou na conferência do código, mesmo com uma segunda chance."

DESTINATARIO = {
    "cobrar_transportadora": "transportadora",
    "confirmar_endereco": "cliente",
    "avisar_cliente": "cliente",
    "lembrar_pagamento": "cliente",
    "reenviar": "cd",  # reenvio e refação se executam pelo e-mail ao centro de distribuição
    "refazer_personalizacao": "cd",
}


def _ferramenta(nome: str, descricao: str, campos: dict) -> dict:
    return {
        "type": "function",
        "function": {
            "name": nome,
            "description": descricao,
            "parameters": {
                "type": "object",
                "properties": campos,
                "required": list(campos),
                "additionalProperties": False,
            },
        },
    }


FERRAMENTAS = [
    _ferramenta("enviar_email", "Manda o e-mail que executa a ação.", {
        "destinatario": {"type": "string", "enum": list(DESTINATARIOS)},
        "assunto": {"type": "string"},
        "texto": {"type": "string"},
    }),
    _ferramenta("passar_para_pessoa", "Não manda nada e deixa o caso para uma pessoa.", {
        "motivo": {"type": "string", "description": "Uma ou duas frases."},
    }),
]

INSTRUCOES = """Você é o agente de operações de um grupo de e-commerce. Uma regra do código já liberou uma \
ação para este pedido. Decida: executar, chamando enviar_email, ou chamar passar_para_pessoa.

Decisão
- O normal é executar. Os limites de gasto já foram conferidos. O problema registrado basta como prova: não há \
fotos, histórico de conversa nem motivo de devolução, e a falta deles não é motivo para passar adiante.
- A ação é o remédio do problema. Avaria, vazamento e item faltante só aparecem depois da entrega: reenviar um \
pedido já entregue é o normal. Pedido devolvido pela transportadora se reenvia.
- Passe para uma pessoa quando os fatos mostrarem que executar não faz sentido ou pode piorar a situação, e diga o \
motivo citando o fato.
- Você não muda a ação, o destinatário nem valores.

E-mail
- Português do Brasil, simples e direto. Frases curtas. Cite o número do pedido.
- Use só os fatos recebidos. Não invente causa, prazo, data, número, nome de pessoa, link, telefone, código de \
rastreio nem valor em reais. Não se sabe quando o rastreio parou: a data do registro é só quando o problema foi aberto.
- Ao cliente: comece com "Olá", sem nome, e assine "Equipe" e a marca. Não prometa reembolso, reenvio, desconto \
nem data. Não cite causas internas, transportadora, centro de distribuição, lote ou impressora. O contato é \
responder ao e-mail.
- À transportadora e ao cd: assine "Equipe de Operações"."""


@dataclass(frozen=True)
class Tarefa:
    """O que a regra liberou. `impressora_a_evitar` só existe na refação que precisa sair de outra."""

    pedido: Pedido
    acao: str
    impressora_a_evitar: str | None = None

    @property
    def destinatario(self) -> str:
        return DESTINATARIO[self.acao]


def fatos(tarefa: Tarefa) -> str:
    """Tudo o que o modelo sabe do caso. Sem cliente, valores, custos nem cidade."""
    p = tarefa.pedido
    linhas = [
        f"Pedido {p.order_id}, marca {p.marca}. Produto: {p.produto}. Quantidade de itens: {p.qtd_itens}.",
        f"Problema: {rotulos.TIPOS[p.tipo]}. {O_QUE_E[p.tipo]}",
        f"Status do atendimento: {rotulos.STATUS[p.status]}.",
        *descrever(p),
    ]
    if tarefa.destinatario == "transportadora":
        linhas.append(f"Transportadora: {p.transportadora}.")
    if tarefa.destinatario == "cd":
        linhas.append(f"Centro de distribuição: {p.cd}. SKU: {p.sku}. Lote: {p.lote}.")
        alerta = alerta_do_pedido(p)
        if alerta:
            linhas.append(f"Cuidado ao agir: {alerta}")
        if tarefa.impressora_a_evitar:
            linhas.append(f"A refação precisa sair de outra impressora, não da {tarefa.impressora_a_evitar}.")
    return "\n".join(linhas)


def orientacao(tarefa: Tarefa) -> str:
    if tarefa.destinatario != "cd":
        return orientar_mensagem(tarefa.pedido, tarefa.acao)
    o_que = "o item que falta" if tarefa.pedido.tipo == "item_faltante" else "o produto do pedido"
    verbo = "produzir de novo e enviar" if tarefa.acao == "refazer_personalizacao" else "enviar de novo"
    conferir = " Peça para conferir o endereço antes." if tarefa.pedido.tipo == "devolvido_transportadora" else ""
    return (
        f"Ao cd. É a ordem de execução: peça para {verbo} {o_que}, com os cuidados listados, e para responder "
        f"confirmando quando sair.{conferir}"
    )


def decidir(tarefa: Tarefa, conversar: Conversar, tempo_limite: float) -> dict:
    """Devolve `resultado`, `destinatario`, `assunto`, `texto` e `motivo`. Não envia nada."""
    mensagens = [
        {"role": "system", "content": INSTRUCOES},
        {"role": "user", "content": (
            f"Ação liberada: {ROTULOS[tarefa.acao]}. Destinatário: {tarefa.destinatario}.\n"
            f"Orientação: {orientacao(tarefa)}\nFatos conferidos:\n{fatos(tarefa)}"
        )},
    ]
    recusado = False  # alguma resposta veio com conteúdo, mas não passou na conferência
    for _ in range(TENTATIVAS):
        chamadas, erros = [], ["chame enviar_email ou passar_para_pessoa, com JSON válido"]
        try:
            resposta = conversar(mensagens, FERRAMENTAS, "required", tempo_limite)
            chamadas = resposta["choices"][0]["message"].get("tool_calls") or []
            if chamadas:
                funcao = chamadas[0]["function"]
                argumentos = ler_argumentos(funcao.get("arguments"))
                if argumentos is not None:
                    resultado, erros = _conferir(funcao["name"], argumentos, tarefa)
                    if not erros:
                        return resultado
                    recusado = True
        except ChamadaInvalida:
            pass
        except (KeyError, IndexError, TypeError, AttributeError):
            raise FalhaDoModelo from None
        pedir_correcao(mensagens, chamadas, erros)
    if recusado:
        return _passou(NAO_PASSOU)
    raise RespostaInvalida


def _conferir(nome: str, argumentos: dict, tarefa: Tarefa) -> tuple[dict | None, list[str]]:
    if nome == "enviar_email":
        erros = validar_email(argumentos, tarefa.acao, tarefa.destinatario, tarefa.pedido, fatos(tarefa))
        if erros:
            return None, erros
        campos = {c: argumentos[c] for c in ("destinatario", "assunto", "texto")}
        return {"resultado": "enviado", **campos, "motivo": None}, []
    if nome == "passar_para_pessoa":
        motivo = argumentos.get("motivo")
        if not isinstance(motivo, str) or not 0 < len(motivo) <= TAMANHO_DO_MOTIVO:
            return None, [f"motivo precisa ser um texto de até {TAMANHO_DO_MOTIVO} caracteres"]
        erros = contradicoes(motivo, tarefa.pedido)
        return (None, erros) if erros else (_passou(motivo), [])
    return None, ["ferramenta inexistente: use enviar_email ou passar_para_pessoa"]


def _passou(motivo: str) -> dict:
    return {
        "resultado": "passou_para_pessoa",
        "destinatario": None,
        "assunto": None,
        "texto": None,
        "motivo": motivo,
    }


def pedir_correcao(mensagens: list[dict], chamadas: list[dict], erros: list[str]) -> None:
    correcao = (
        "Recusado. Chame a ferramenta de novo, com todos os campos e só corrigindo o que segue: " + "; ".join(erros)
    )
    if not chamadas:
        mensagens.append({"role": "user", "content": correcao})
        return
    mensagens.append({"role": "assistant", "content": "", "tool_calls": chamadas})
    for chamada in chamadas:  # a API exige uma resposta para cada chamada
        mensagens.append({
            "role": "tool",
            "tool_call_id": chamada["id"],
            "name": chamada["function"]["name"],
            "content": correcao,
        })
