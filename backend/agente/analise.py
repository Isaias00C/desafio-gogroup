"""A IA analisa um pedido e decide, numa chamada só.

Vão todos os fatos e o custo de cada opção, já calculados pelo código: não há vai e volta de
consultas, para caber num lote. O código confere a resposta, com uma segunda chance. As travas
vêm depois, em `services.travas`: o modelo não sabe os limites e não libera nada.
"""

from agente import executor
from agente.consultas import EFEITO_DA_ACAO, O_QUE_E
from agente.fatos import descrever
from agente.laco import Conversar
from agente.provedores import ChamadaInvalida, FalhaDoModelo
from agente.validacao import CONFIANCAS, DESTINATARIOS, ler_argumentos, validar_analise
from services.causas import alerta_do_pedido, causa_do_pedido
from services.decisao import ROTULOS
from services.fila import Excecao
from services.risco import TIPOS_DE_UM_ITEM, alto_valor
from utils import rotulos
from utils.formato import reais

VERSAO = 1  # suba a cada mudança nos fatos, nas instruções ou na conferência
TENTATIVAS = 2
NOME = "registrar_decisao"
CAMPOS = ("alarme_falso", "diagnostico", "acao", "justificativa", "confianca", "mensagem")
# Para quem vai a mensagem que executa cada ação. Encerrar alarme falso não tem mensagem.
DESTINATARIO = {**executor.DESTINATARIO, "reembolsar": "cliente"}

INSTRUCOES = """Você é o agente de operações de um grupo de e-commerce brasileiro. Analise o pedido com problema \
e registre a decisão com registrar_decisao. Você recebe todos os fatos que existem: não há o que consultar.

Decisão
- alarme_falso: true só quando o pedido foi aberto como atraso e os fatos mostram que não há atraso.
- acao: uma das opções listadas. Os custos e valores já foram calculados: não refaça a conta. O valor \
recuperável é uma média e não decide sozinho. Considere o status, o histórico do cliente e o risco de repetir o erro.
- diagnostico: uma ou duas frases com o que aconteceu. Causa só se os fatos trouxerem uma, como provável.
- justificativa: até três frases com o motivo da ação neste pedido.
- confianca: alta se os fatos apontam um caminho claro; media se falta confirmar algo; baixa se os fatos se \
contradizem ou não bastam para escolher. O problema registrado basta como prova: não há fotos nem histórico \
de conversa, e a falta deles não baixa a confiança.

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


def fatos(excecao: Excecao, outras_do_cliente: int, impressora_a_evitar: str | None = None) -> str:
    """Tudo o que o modelo sabe do caso. Nunca o identificador do cliente."""
    p, c = excecao.pedido, excecao.pedido.cliente
    linhas = [
        f"Pedido {p.order_id}, marca {p.marca}. Produto: {p.produto}. Quantidade de itens: {p.qtd_itens}."
        + (" O pedido tinha brinde." if p.brinde else ""),
        f"Problema registrado: {rotulos.TIPOS[p.tipo]}. {O_QUE_E[p.tipo]}",
        f"Status do atendimento: {rotulos.STATUS[p.status]}.",
        *descrever(p),
        f"Valor pago: {reais(p.valor)}.",
        f"Cliente: {c.n_pedidos} pedidos, {reais(c.receita_acumulada)} de receita acumulada, "
        f"{'é' if alto_valor(c) else 'não é'} de alto valor. Outras exceções abertas: {outras_do_cliente}. "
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


def montar_pedido(excecao: Excecao, texto_dos_fatos: str) -> tuple[list[dict], list[dict]]:
    """As mensagens e a ferramenta da chamada. Também serve para medir o tamanho sem chamar."""
    mensagens = [{"role": "system", "content": INSTRUCOES}, {"role": "user", "content": texto_dos_fatos}]
    return mensagens, [ferramenta([o.acao for o in excecao.opcoes])]


def analisar(excecao: Excecao, texto_dos_fatos: str, conversar: Conversar, tempo_limite: float) -> dict:
    """Devolve a decisão conferida, ou `reprovada`, com as `recusas` de cada tentativa.

    Sem resposta que passe, os campos da decisão vêm nulos e `rascunho` traz o que foi recusado,
    só para a conferência manual.
    """
    mensagens, ferramentas = montar_pedido(excecao, texto_dos_fatos)
    acoes = [o.acao for o in excecao.opcoes]
    escolha = {"type": "function", "function": {"name": NOME}}
    recusas: list[str] = []
    rascunho = None
    for _ in range(TENTATIVAS):
        chamadas, erros = [], [f"chame {NOME}, com JSON válido"]
        try:
            resposta = conversar(mensagens, ferramentas, escolha, tempo_limite)
            chamadas = resposta["choices"][0]["message"].get("tool_calls") or []
            if chamadas and chamadas[0]["function"]["name"] == NOME:
                argumentos = ler_argumentos(chamadas[0]["function"].get("arguments"))
                if argumentos is not None:
                    erros = validar_analise(argumentos, excecao.pedido, acoes, texto_dos_fatos, DESTINATARIO)
                    rascunho = {campo: argumentos.get(campo) for campo in CAMPOS}
                    if not erros:
                        return {**_limpa(rascunho), "reprovada": False, "recusas": recusas, "rascunho": None}
        except ChamadaInvalida:
            pass
        except (KeyError, IndexError, TypeError, AttributeError):
            raise FalhaDoModelo from None
        recusas.append("; ".join(erros))
        executor.pedir_correcao(mensagens, chamadas, erros)
    return {**dict.fromkeys(CAMPOS), "reprovada": True, "recusas": recusas, "rascunho": rascunho}


def _limpa(decisao: dict) -> dict:
    """Só os campos combinados. Ação sem mensagem fica com a mensagem nula."""
    mensagem = decisao["mensagem"] if decisao["acao"] in DESTINATARIO else None
    if mensagem:
        mensagem = {c: mensagem[c] for c in ("destinatario", "assunto", "texto")}
    return {**decisao, "mensagem": mensagem}
