"""Fatos conferidos de um pedido: entrega, prazo, atraso, datas e perfil do cliente.

Vão para o modelo em frases prontas. Depois, `contradicoes` procura nos textos dele
afirmações que negam esses fatos. A leitura é frase a frase, por padrões: pega as formas
comuns de errar, não todas as possíveis.
"""

import re

from services.pedidos import Pedido
from services.prazos import HOJE
from services.risco import alto_valor

_DIA = r"(\d{1,2}/\d{1,2}(?:/\d{4})?)"


def _data(dia) -> str:
    return dia.strftime("%d/%m/%Y")


def _dias_uteis(quantidade: int) -> str:
    return f"{quantidade} dia útil" if quantidade == 1 else f"{quantidade} dias úteis"


def descrever(pedido: Pedido) -> list[str]:
    prometida = _data(pedido.prometida_correta)
    atraso = _dias_uteis(pedido.dias_atraso)
    if pedido.data_entrega:
        fatos = [f"O pedido JÁ FOI ENTREGUE ao cliente em {_data(pedido.data_entrega)}."]
        if pedido.dias_atraso:
            fatos.append(f"Chegou com {atraso} de atraso: o prazo era {prometida}.")
        else:
            fatos.append(f"Chegou NO PRAZO, que era {prometida}. Não houve atraso.")
    else:
        fatos = [f"O pedido NÃO FOI ENTREGUE até hoje, {_data(HOJE)}."]
        if pedido.dias_atraso:
            fatos.append(f"Está com {atraso} de atraso: o prazo era {prometida}.")
        else:
            fatos.append(f"Ainda está NO PRAZO, que vai até {prometida}. Não há atraso.")
    dias = (HOJE - pedido.data_abertura).days
    ha = "hoje" if dias == 0 else "há 1 dia" if dias == 1 else f"há {dias} dias"
    fatos.append(f"O problema foi registrado em {_data(pedido.data_abertura)}, {ha}.")
    return fatos


# Frase que nega, condiciona ou pergunta não afirma nada.
_NAO_AFIRMA = re.compile(
    r"\b(?:não|nao|nem|nunca|sem|se|caso|quando|assim que|até que|antes de|para que|confirm\w*|verific\w*|"
    r"inform\w*|deveria\w*|poderia\w*|devia|previst\w+|prometid\w+|fora)\b",
    re.IGNORECASE,
)
_DIZ_QUE_NAO_CHEGOU = re.compile(
    r"\b(?:não|nunca)\s+(?:\w+\s+){0,3}?(?:entregu\w+|chegou|recebid[oa]|recebeu|chegaram)\b|"
    r"\bnão\s+(?:houve|há|consta|existe)\s+(?:\w+\s+){0,3}?entrega\b|"
    r"\bsem\s+(?:a\s+|ter\s+sido\s+)?(?:(?:registro|confirmação|conclusão)\s+d[ea]\s+)?entreg(?:a|ue)\b|"
    r"\bentrega\s+(?:ainda\s+)?(?:não\s+(?:foi\s+)?\w+|pendente|em\s+aberto|incompleta)|"
    r"\b(?:aguarda\w*|pendente\s+de)\s+(?:a\s+)?entrega\b|\bem\s+trânsito\b|\ba\s+caminho\b",
    re.IGNORECASE,
)
_DIZ_QUE_CHEGOU = re.compile(
    r"\b(?:foi|está|consta\s+como|pedido|sendo)\s+(?:já\s+)?entregue\b(?!\s+(?:à|a)\s+transportadora)|"
    r"\bentregue\s+(?:em\s+\d|no\s+prazo|com\s+atraso|ao\s+cliente)|"
    r"\b(?:já\s+)?chegou\s+(?:\w+\s+)?(?:avariad|danificad|com\b|ao\s+cliente|no\s+prazo|atrasad|em\s+\d)|"
    r"\bentrega\s+(?:já\s+)?(?:foi\s+)?(?:realizada|concluída|efetuada)\b|"
    r"\bcliente\s+(?:já\s+)?recebeu\b",
    re.IGNORECASE,
)
_DIZ_ATRASADO = re.compile(
    r"\b(?:está|encontra-se|segue|chegou|foi\s+entregue|pedido|entregue)\s+(?:\w+\s+)?"
    r"(?:atrasad\w+|em\s+atraso|com\s+(?:\w+\s+)?atraso|fora\s+do\s+prazo)\b|"
    r"\b(?:após|depois\s+d|passou\s+d|ultrapassou\s+)o\s+prazo\b",
    re.IGNORECASE,
)
_DIZ_NO_PRAZO = re.compile(
    r"\b(?:está|segue|chegou|entregue|pedido|ainda)\s+(?:\w+\s+)?(?:no|dentro\s+do)\s+prazo\b|"
    r"\b(?:sem|não\s+há|não\s+houve|não\s+tem)\s+atrasos?\b(?!\s+\w*recorrente)|\bnão\s+est[áa]\s+atrasad\w+",
    re.IGNORECASE,
)
_DIAS_DE_ATRASO = re.compile(
    r"(\d+)\s+dias?(?:\s+(?:úteis|útil|corridos))?\s+(?:de\s+atraso|em\s+atraso|atrasad\w+|após\s+o\s+prazo)|"
    r"\batras\w+\s+(?:em|há|por|de|é\s+de)\s+(\d+)\s+dias?",
    re.IGNORECASE,
)
_ENTREGUE_EM = re.compile(rf"\bentregue\s+(?:ao\s+cliente\s+)?(?:em|no\s+dia)\s+{_DIA}", re.IGNORECASE)
_PRAZO_EM = re.compile(
    rf"\b(?:prometid\w+|previst\w+|prazo)\s+(?:\w+\s+){{0,3}}?{_DIA}", re.IGNORECASE
)
_DIAS_ABERTO = re.compile(
    r"\b(?:abert\w+|registrad\w+)\s+(?:há|por|faz)\s+(\d+)\s+dias?\b|"
    r"(\d+)\s+dias?(?:\s+corridos)?\s+(?:em\s+aberto|desde\s+o\s+registro)\b",
    re.IGNORECASE,
)
_ALTO_VALOR = re.compile(r"\b(?:cliente|perfil)\s+(?:\w+\s+)?(?:de\s+)?alto\s+valor\b", re.IGNORECASE)

# "O item do seu pedido não chegou" fala do item, não do pedido.
_COMPLEMENTO = re.compile(
    r"\b(?:do|no|deste|neste|desse|nesse)\s+(?:seu\s+|mesmo\s+)?(?:pedido|compra)(?:\s+\w*\d\w*)?", re.IGNORECASE
)
_ASSUNTO = re.compile(
    r"\b(?P<pedido>pedido|encomenda|compra|pacote)\b|"
    r"\b(?P<novo>nov[oa]|reposição|substitut\w+|reenvio|outr[oa])\b|"
    r"\b(?P<item>item|itens|brinde|produtos?|unidade|parte)\b",
    re.IGNORECASE,
)


def contradicoes(texto: str, pedido: Pedido) -> list[str]:
    """Problemas encontrados, em frases que servem de correção para o modelo."""
    erros = []
    for frase in re.split(r"(?<=[.!?;])\s+|\n+", texto):
        if frase.strip():
            erros += _conferir_frase(frase.strip(), pedido)
    return list(dict.fromkeys(erros))


def _conferir_frase(frase: str, pedido: Pedido) -> list[str]:
    fatos = descrever(pedido)
    erros = []

    def recusar(trecho: str, fato: str) -> None:
        erros.append(f"'{trecho.strip()}' contradiz os dados. O certo: {fato}")

    if pedido.entregue:
        for achado in _DIZ_QUE_NAO_CHEGOU.finditer(frase):
            if not _fala_de_item_que_falta(frase, achado, pedido):
                recusar(achado[0], fatos[0])
    elif not frase.endswith("?"):
        for achado in _afirmados(_DIZ_QUE_CHEGOU, frase):
            recusar(achado[0], fatos[0])

    if pedido.dias_atraso == 0:
        for achado in _afirmados(_DIZ_ATRASADO, frase):
            recusar(achado[0], fatos[1])
    else:
        for achado in _DIZ_NO_PRAZO.finditer(frase):
            if not _NAO_AFIRMA.search(_antes(frase, achado)) and "não foi" not in achado[0].lower():
                recusar(achado[0], fatos[1])

    for achado in _DIAS_DE_ATRASO.finditer(frase):
        if int(achado[1] or achado[2]) != pedido.dias_atraso:
            recusar(achado[0], fatos[1])
    for achado in _ENTREGUE_EM.finditer(frase):
        afirma = not _NAO_AFIRMA.search(_antes(frase, achado))
        if afirma and (pedido.data_entrega is None or not _mesmo_dia(achado[1], pedido.data_entrega)):
            recusar(achado[0], fatos[0])
    for achado in _PRAZO_EM.finditer(frase):
        if not _mesmo_dia(achado[1], pedido.prometida_correta):
            recusar(achado[0], fatos[1])
    if not alto_valor(pedido.cliente):
        for achado in _afirmados(_ALTO_VALOR, frase):
            recusar(achado[0], "o cliente não é de alto valor.")
    return erros


def dias_em_aberto_citados(texto: str) -> set[int]:
    return {int(achado[1] or achado[2]) for achado in _DIAS_ABERTO.finditer(texto)}


def _antes(frase: str, achado: re.Match) -> str:
    """A mesma oração, antes do trecho: 'não' em outra oração não muda o sentido."""
    return re.split(r"[,;:]|\b(?:mas|porém|e)\b", frase[: achado.start()])[-1]


def _afirmados(padrao: re.Pattern, frase: str) -> list[re.Match]:
    return [a for a in padrao.finditer(frase) if not _NAO_AFIRMA.search(_antes(frase, a))]


def _mesmo_dia(escrito: str, dia) -> bool:
    partes = escrito.split("/")
    return (int(partes[0]), int(partes[1])) == (dia.day, dia.month)


def _fala_de_item_que_falta(frase: str, achado: re.Match, pedido: Pedido) -> bool:
    """Num pedido entregue, pode faltar um item ou uma reposição ainda não ter chegado."""
    antes = _COMPLEMENTO.sub("", frase[: achado.start()])
    assuntos = list(_ASSUNTO.finditer(antes))
    # "O cliente não recebeu o brinde": o assunto vem depois do verbo.
    depois = _ASSUNTO.search(_COMPLEMENTO.sub("", frase[achado.end() : achado.end() + 40]))
    if "receb" in achado[0].lower() and depois:
        assunto = depois.lastgroup
    else:
        assunto = assuntos[-1].lastgroup if assuntos else "pedido"
        if assunto == "item" and len(assuntos) > 1 and assuntos[-2].lastgroup == "novo":
            assunto = "novo"
    return assunto == "novo" or (assunto == "item" and pedido.tipo == "item_faltante")
