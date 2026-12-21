"""A IA analisa um pedido e decide: consulta mais dados se quiser, escolhe a ação ou passa para uma pessoa.

Os fatos e o custo de cada opção já vão calculados pelo código. O código confere a resposta, com uma
segunda chance. As travas vêm depois, em `services.travas`: o modelo não sabe os limites e não libera nada.
"""

import json
import re

from agente import executor
from agente.consultas import CONSULTAS, EFEITO_DA_ACAO, O_QUE_E
from agente.fatos import descrever
from agente.laco import Conversar
from agente.provedores import ChamadaInvalida, FalhaDoModelo
from agente.validacao import CONFIANCAS, DESTINATARIOS, ler_argumentos, validar_analise
from services.causas import alerta_do_pedido, causa_do_pedido
from services.decisao import ROTULOS
from services.esforco import NIVEIS
from services.fila import Excecao
from services.operacao import Operacao
from services.risco import TIPOS_DE_UM_ITEM, alto_valor
from utils import rotulos
from utils.formato import reais

# Suba a cada mudança nos fatos, nas instruções ou na conferência: todas as análises são refeitas.
VERSAO = 4  # 4: a IA pode consultar dados e passar o caso para uma pessoa; 3: a complexidade vem com três sinais de sim ou não e o código só desfaz contradição; 2: sem as exceções do cliente nos fatos e com o motivo da complexidade
TENTATIVAS = 2
RODADAS_DE_CONSULTA = 2
MAXIMO_DE_CHAMADAS = RODADAS_DE_CONSULTA + TENTATIVAS  # por caso
DIFERENCA_PEQUENA = 5.0  # em reais, entre as duas melhores opções
# O histórico do cliente fica de fora: traria as outras exceções dele, que não contam na decisão.
CONSULTAS_DA_ANALISE = ("consultar_transportadora", "buscar_casos_parecidos", "investigar_causa")
NOME = "registrar_decisao"
CAMPOS = (
    "alarme_falso", "diagnostico", "acao", "justificativa", "confianca",
    "precisa_contato_externo", "fatos_contraditorios", "exige_julgamento",
    "complexidade", "motivo_da_complexidade", "passar_para_pessoa", "motivo_para_pessoa", "mensagem",
)
SINAIS = ("precisa_contato_externo", "fatos_contraditorios", "exige_julgamento")
MAXIMO_DO_MOTIVO = 200
# Para quem vai a mensagem que executa cada ação. Encerrar alarme falso não tem mensagem.
DESTINATARIO = {**executor.DESTINATARIO, "reembolsar": "cliente"}

INSTRUCOES = """Você é o agente de operações de um grupo de e-commerce brasileiro. Analise o pedido com problema \
e registre a decisão com registrar_decisao. A decisão é sua: se nada a barrar, a ação sai sem ninguém revisar.

Decisão
- alarme_falso: true só quando o pedido foi aberto como atraso e os fatos mostram que não há atraso.
- acao: uma das opções listadas. Os custos e valores já foram calculados: não refaça a conta. O valor \
recuperável é uma média e não decide sozinho: ele não considera o status, os dias em aberto, a causa nem a chance de \
repetir o erro. Considere você. Se a opção de maior valor não for a melhor para o caso, escolha outra e diga por quê.
- diagnostico: uma ou duas frases com o que aconteceu. Causa só se os fatos trouxerem uma, como provável.
- justificativa: até três frases com o motivo da ação neste pedido.
- confianca: alta se os fatos apontam um caminho claro; media se falta confirmar algo; baixa se os fatos se \
contradizem ou não bastam para escolher. O problema registrado basta como prova: não há fotos nem histórico \
de conversa, e a falta deles não baixa a confiança.
- sinais do esforço, três campos de sim ou não, respondidos antes do nível: precisa_contato_externo é true se \
alguém precisa falar com a transportadora, o cliente ou o estoque antes de o caso fechar; fatos_contraditorios \
é true se os fatos se contradizem; exige_julgamento é true se a escolha entre as opções não é óbvia, se há risco \
jurídico ou se o dinheiro envolvido está perto dos limites.
- complexidade: o trabalho que uma pessoa teria para resolver o caso; a fila trata os simples primeiro. \
simples: a ação é clara e basta conferir e aprovar a ação e a mensagem (todos os sinais false). media: só \
precisa_contato_externo é true. complexa: fatos_contraditorios ou exige_julgamento é true. Use os três níveis: \
quase todo caso precisa de contato externo, mas isso sozinho não o torna complexo.
- motivo_da_complexidade: uma frase curta com o que levou a esse nível, como "basta confirmar o endereço" ou \
"os fatos se contradizem".
- passar_para_pessoa: true quando você não deve resolver este caso sozinho. Use quando: os fatos se contradizem; \
o cuidado ao agir mostra que a ação pode repetir o erro e a mensagem não basta para evitar isso; falta uma \
informação que só uma pessoa consegue e que mudaria a ação; ou o cliente já procurou muito o atendimento e uma \
mensagem automática pode piorar a situação. O normal é false: passar um caso que você podia resolver gasta o tempo \
do time. Valor alto, falta de foto e gasto não são motivo: o código cuida dos limites de dinheiro.
- motivo_para_pessoa: com true, uma ou duas frases com o fato que levou a isso e o que a pessoa precisa resolver. \
Com false, deixe vazio. Nos dois casos, escolha a ação que recomenda e escreva a mensagem dela.

Fatos
- Nada do que escrever pode negar o que os fatos dizem sobre entrega, prazo, atraso e datas.
- Não invente causa, prazo, data, número, valor, nome de pessoa, link, telefone nem código de rastreio. Copie \
valores em reais e datas como vieram. Não some nem arredonde.

Mensagem
- Siga a orientação da ação escolhida. Se ela disser que não há mensagem, mande null.
- Português do Brasil, simples e direto. Frases curtas. Cite o número do pedido.
- Ao cliente: comece com "Olá", sem nome, e assine "Equipe" e a marca. Não dê prazo nem ofereça nada além da \
ação. Não cite custos, causas internas, transportadora, centro de distribuição, lote ou impressora.
- À transportadora e ao cd: assine "Equipe de Operações"."""

INSTRUCOES_DE_CONSULTA = """Consultas
- Antes de registrar, você pode chamar consultar_dados: a rota da transportadora e as alternativas, os casos \
parecidos ou a causa provável. Peça só o que pode mudar a sua decisão, tudo de uma vez.
- Se os fatos já bastam, registre direto. Não consulte por consultar.
- O que as consultas devolvem são fatos: valem as mesmas regras de citação. Não calcule taxa de falha."""

CONSULTAR = {
    "type": "function",
    "function": {
        "name": "consultar_dados",
        "description": "Consulta dados que não estão nos fatos. "
        + " ".join(f"{nome}: {CONSULTAS[nome][0]}." for nome in CONSULTAS_DA_ANALISE),
        "parameters": {
            "type": "object",
            "properties": {
                "consultas": {"type": "array", "items": {"type": "string", "enum": list(CONSULTAS_DA_ANALISE)}}
            },
            "required": ["consultas"],
            "additionalProperties": False,
        },
    },
}
CAMPO_NO_TEXTO = re.compile(r'(?:</\w+>)?\s*<parameter name="(\w+)">')
FIM_DE_CAMPO = re.compile(r"</\w+>\s*$")
SO_CONSULTAR = {"type": "function", "function": {"name": "consultar_dados"}}
SO_REGISTRAR = {"type": "function", "function": {"name": NOME}}


def ferramenta(acoes: list[str]) -> dict:
    """O modelo só consegue registrar uma das ações possíveis para o pedido."""
    mensagem = {
        "type": "object",
        "properties": {
            "destinatario": {"type": "string", "enum": list(DESTINATARIOS)},
            "assunto": {"type": "string"},
            "texto": {"type": "string"},
        },
        "required": ["destinatario", "assunto", "texto"],
        "additionalProperties": False,
    }
    campos = {
        "alarme_falso": {"type": "boolean"},
        "diagnostico": {"type": "string"},
        "acao": {"type": "string", "enum": acoes},
        "justificativa": {"type": "string"},
        "confianca": {"type": "string", "enum": list(CONFIANCAS)},
        **{sinal: {"type": "boolean"} for sinal in SINAIS},
        "complexidade": {"type": "string", "enum": list(NIVEIS)},
        "motivo_da_complexidade": {"type": "string"},
        "passar_para_pessoa": {"type": "boolean"},
        "motivo_para_pessoa": {"type": "string"},
        "mensagem": {"anyOf": [mensagem, {"type": "null"}]},
    }
    return {
        "type": "function",
        "function": {
            "name": NOME,
            "description": "Registra a análise e a decisão sobre o pedido.",
            "parameters": {
                "type": "object",
                "properties": campos,
                "required": list(CAMPOS),
                "additionalProperties": False,
            },
        },
    }


def _orientacao(excecao: Excecao, acao: str, impressora_a_evitar: str | None) -> str:
    p = excecao.pedido
    if acao == "encerrar_alarme_falso":
        return "Não há mensagem."
    if acao == "reembolsar":
        o_que = "o valor do item com problema" if p.tipo in TIPOS_DE_UM_ITEM else "o valor do pedido"
        return (
            f"Ao cliente. Peça desculpas pelo problema e diga que {o_que} será reembolsado. Não escreva o valor, "
            "não dê prazo e não ofereça mais nada."
        )
    evitar = impressora_a_evitar if acao == "refazer_personalizacao" else None
    return executor.orientacao(executor.Tarefa(p, acao, evitar))


def fatos(excecao: Excecao, impressora_a_evitar: str | None = None) -> str:
    """Tudo o que o modelo sabe do caso. Nunca o identificador do cliente nem as exceções abertas dele: a trava cuida disso."""
    p, c = excecao.pedido, excecao.pedido.cliente
    linhas = [
        f"Pedido {p.order_id}, marca {p.marca}. Produto: {p.produto}. Quantidade de itens: {p.qtd_itens}."
        + (" O pedido tinha brinde." if p.brinde else ""),
        f"Problema registrado: {rotulos.TIPOS[p.tipo]}. {O_QUE_E[p.tipo]}",
        f"Status do atendimento: {rotulos.STATUS[p.status]}.",
        *descrever(p),
        # Com o pagamento pendente, "pago" contradiria o problema e a IA passaria o caso adiante por isso.
        f"Valor {'do pedido' if p.tipo == 'pagamento_pendente' else 'pago'}: {reais(p.valor)}.",
        f"Cliente: {c.n_pedidos} pedidos, {reais(c.receita_acumulada)} de receita acumulada, "
        f"{'é' if alto_valor(c) else 'não é'} de alto valor. "
        f"Contatos com o atendimento em 12 meses: {c.contatos_12_meses}.",
        f"Transportadora: {p.transportadora}, para {p.uf}. Centro de distribuição: {p.cd}, turno da {p.turno}. "
        f"SKU: {p.sku}. Lote: {p.lote}." + (f" Impressora: {p.maquina}." if p.maquina else ""),
    ]
    causa = causa_do_pedido(p)
    if causa:
        linhas.append(f"Causa provável, pela concentração de casos parecidos: {causa.titulo}.")
    alerta = alerta_do_pedido(p)
    if alerta:
        linhas.append(f"Cuidado ao agir: {alerta}")
    if impressora_a_evitar:
        linhas.append(f"Uma refação precisa sair de outra impressora, não da {impressora_a_evitar}.")
    linhas.append(f"Perda esperada se ninguém tratar (valor em risco): {reais(excecao.risco.total)}.")
    linhas.append("Opções:")
    linhas += [
        f"- {o.acao} ({ROTULOS[o.acao]}): {EFEITO_DA_ACAO[o.acao]} Custo {reais(o.custo)}. "
        f"Valor recuperável {reais(o.valor_recuperavel)}.\n  Orientação da mensagem: "
        f"{_orientacao(excecao, o.acao, impressora_a_evitar)}"
        for o in excecao.opcoes
    ]
    return "\n".join(linhas)


def opcoes_proximas(excecao: Excecao) -> bool:
    """As duas melhores opções valem quase o mesmo: a conta não decide, e a IA investiga antes."""
    valores = sorted((o.valor_recuperavel for o in excecao.opcoes), reverse=True)
    return len(valores) > 1 and valores[0] - valores[1] < DIFERENCA_PEQUENA


def _pode_consultar(excecao: Excecao, operacao: Operacao | None) -> bool:
    return operacao is not None and len(excecao.opcoes) > 1


def montar_pedido(
    excecao: Excecao, texto_dos_fatos: str, operacao: Operacao | None = None
) -> tuple[list[dict], list[dict]]:
    """As mensagens e as ferramentas da chamada. Também serve para medir o tamanho sem chamar."""
    registrar = ferramenta([o.acao for o in excecao.opcoes])
    instrucoes, ferramentas = INSTRUCOES, [registrar]
    if _pode_consultar(excecao, operacao):
        instrucoes, ferramentas = f"{INSTRUCOES}\n\n{INSTRUCOES_DE_CONSULTA}", [CONSULTAR, registrar]
        if opcoes_proximas(excecao):
            texto_dos_fatos += "\nAs opções têm valores quase iguais: consulte os dados antes de decidir."
    mensagens = [{"role": "system", "content": instrucoes}, {"role": "user", "content": texto_dos_fatos}]
    return mensagens, ferramentas


class _Consultas:
    """O que a IA pediu para ver neste caso, e o texto que serve para conferir o que ela cita."""

    def __init__(self, excecao: Excecao, operacao: Operacao | None) -> None:
        self._excecao, self._operacao = excecao, operacao
        self.feitas: list[dict] = []
        self.textos: dict[str, str] = {}

    @property
    def texto(self) -> str:
        return "\n".join(self.textos.values())

    def responder(self, chamada: dict) -> str:
        pedidas = (ler_argumentos(chamada["function"].get("arguments")) or {}).get("consultas")
        if not isinstance(pedidas, list) or not pedidas:
            return "Informe ao menos uma consulta."
        respostas = []
        for nome in dict.fromkeys(str(p) for p in pedidas):
            if nome not in CONSULTAS_DA_ANALISE:
                respostas.append(f"{nome}: consulta inexistente.")
                continue
            if nome not in self.textos:
                resultado = CONSULTAS[nome][1](self._excecao, self._operacao)
                self.textos[nome] = json.dumps(resultado.dados, ensure_ascii=False)
                self.feitas.append({"consulta": nome, "resumo": resultado.resumo})
            respostas.append(f"{nome}: {self.textos[nome]}")
        return "\n".join(respostas)


def analisar(
    excecao: Excecao, texto_dos_fatos: str, conversar: Conversar, tempo_limite: float, operacao: Operacao | None = None
) -> dict:
    """Devolve a decisão conferida, ou `reprovada`, com as `recusas` de cada tentativa.

    Com `operacao` e mais de uma opção, a IA pode consultar os dados antes de registrar: ela escolhe se
    consulta e o quê. Sem resposta que passe, os campos da decisão vêm nulos e `rascunho` traz o que foi
    recusado, só para a conferência manual.
    """
    mensagens, ferramentas = montar_pedido(excecao, texto_dos_fatos, operacao)
    acoes = [o.acao for o in excecao.opcoes]
    consultas = _Consultas(excecao, operacao)
    rodadas_livres = RODADAS_DE_CONSULTA if _pode_consultar(excecao, operacao) else 0
    exige_consulta = rodadas_livres > 0 and opcoes_proximas(excecao)
    recusas: list[str] = []
    rascunho = None
    while len(recusas) < TENTATIVAS:
        falta_consultar = exige_consulta and not consultas.feitas and rodadas_livres > 0
        pode_consultar = rodadas_livres > 0 and not recusas
        escolha = SO_CONSULTAR if falta_consultar else "required" if pode_consultar else SO_REGISTRAR
        chamadas, erros = [], [f"chame {NOME}, com JSON válido"]
        try:
            resposta = conversar(mensagens, ferramentas, escolha, tempo_limite)
            chamadas = resposta["choices"][0]["message"].get("tool_calls") or []
            registro = next((c for c in chamadas if c["function"]["name"] == NOME), None)
            if pode_consultar and any(c["function"]["name"] == CONSULTAR["function"]["name"] for c in chamadas):
                rodadas_livres -= 1
                _responder_consultas(mensagens, chamadas, consultas)
                continue
            if registro and falta_consultar:  # nem todo provedor obriga a ferramenta pedida: cobra uma vez
                rodadas_livres, exige_consulta = rodadas_livres - 1, False
                executor.pedir_correcao(mensagens, chamadas, ["use consultar_dados antes de registrar a decisão"])
                continue
            if registro:
                argumentos = _separar_campos(ler_argumentos(registro["function"].get("arguments")))
                if argumentos is not None:
                    conhecido = f"{texto_dos_fatos}\n{consultas.texto}"
                    erros = validar_analise(argumentos, excecao.pedido, acoes, conhecido, DESTINATARIO)
                    rascunho = {campo: argumentos.get(campo) for campo in CAMPOS}
                    if not erros:
                        return {
                            **_limpa(rascunho), **_consultado(consultas),
                            "reprovada": False, "recusas": recusas, "rascunho": None,
                        }
        except ChamadaInvalida:
            pass
        except (KeyError, IndexError, TypeError, AttributeError):
            raise FalhaDoModelo from None
        recusas.append("; ".join(erros))
        executor.pedir_correcao(mensagens, chamadas, erros)
    return {
        **dict.fromkeys(CAMPOS), **_consultado(consultas), "reprovada": True, "recusas": recusas, "rascunho": rascunho
    }


def _separar_campos(argumentos: dict | None) -> dict | None:
    """O modelo às vezes fecha um campo e escreve o seguinte dentro do texto dele. Devolve cada um ao seu lugar."""
    if argumentos is None:
        return None
    separados = dict(argumentos)
    for campo, valor in argumentos.items():
        if not isinstance(valor, str) or not CAMPO_NO_TEXTO.search(valor):
            continue
        separados[campo], *outros = CAMPO_NO_TEXTO.split(valor)
        for nome, texto in zip(outros[::2], outros[1::2], strict=True):
            texto = FIM_DE_CAMPO.sub("", texto).strip()
            if argumentos.get(nome) in (None, ""):  # o que veio no lugar certo vale mais
                separados[nome] = {"true": True, "false": False}.get(texto, texto)
    return separados


def _responder_consultas(mensagens: list[dict], chamadas: list[dict], consultas: _Consultas) -> None:
    mensagens.append({"role": "assistant", "content": "", "tool_calls": chamadas})
    for chamada in chamadas:  # a API exige uma resposta para cada chamada
        nome = chamada["function"]["name"]
        conteudo = "Registre depois de ler as consultas." if nome == NOME else consultas.responder(chamada)
        mensagens.append({"role": "tool", "tool_call_id": chamada["id"], "name": nome, "content": conteudo})


def _consultado(consultas: _Consultas) -> dict:
    """`consultado` fica guardado porque a conferência do texto se repete a cada leitura do arquivo."""
    return {"consultas": consultas.feitas, "consultado": consultas.texto or None}


def _limpa(decisao: dict) -> dict:
    """Só os campos combinados. Ação sem mensagem fica com a mensagem nula."""
    mensagem = decisao["mensagem"] if decisao["acao"] in DESTINATARIO else None
    if mensagem:
        mensagem = {c: mensagem[c] for c in ("destinatario", "assunto", "texto")}
    # Não reprova a análise: sem um nível válido, o código estima. O motivo só vale junto com o nível.
    complexidade = decisao["complexidade"] if decisao["complexidade"] in NIVEIS else None
    sinais = {s: decisao[s] if isinstance(decisao[s], bool) else None for s in SINAIS}
    # A IA dá o nível. O código só desfaz a contradição com os sinais que ela mesma marcou.
    piso = _piso_pelos_sinais(sinais)
    ajustada = bool(complexidade and NIVEIS.index(complexidade) < NIVEIS.index(piso))
    if ajustada:
        complexidade = piso
    motivo = decisao["motivo_da_complexidade"]
    motivo = motivo.strip() if complexidade and isinstance(motivo, str) else ""
    return {
        **decisao,
        **sinais,
        "mensagem": mensagem,
        "complexidade": complexidade,
        "complexidade_ajustada": ajustada,
        "motivo_da_complexidade": motivo[:MAXIMO_DO_MOTIVO] or None,
        "motivo_para_pessoa": decisao["motivo_para_pessoa"].strip() if decisao["passar_para_pessoa"] else None,
    }


def _piso_pelos_sinais(sinais: dict) -> str:
    """O nível mínimo que os sinais marcados pela IA exigem."""
    if sinais["fatos_contraditorios"] or sinais["exige_julgamento"]:
        return "complexa"
    return "media" if sinais["precisa_contato_externo"] else "simples"
