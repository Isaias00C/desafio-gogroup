"""As contas da investigação de padrões: o agente escolhe o recorte, o código mede.

Um recorte se concentra quando a parte dele nos casos de um tipo é bem maior que a parte do mesmo
recorte nos outros pedidos com problema. Os dados não têm o total de pedidos da operação: isto é
concentração, não taxa de falha. Alarmes falsos ficam de fora.
"""

import re
from collections import Counter
from collections.abc import Mapping, Sequence

from services.pedidos import Pedido
from utils import rotulos

NORDESTE = frozenset({"AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"})
NORTE = frozenset({"AC", "AM", "AP", "PA", "RO", "RR", "TO"})
DIMENSOES = {
    "transportadora": "Transportadora", "regiao": "Região", "uf": "Estado", "cd": "Centro de distribuição",
    "turno": "Turno", "maquina": "Impressora", "sku": "Produto", "lote": "Lote", "marca": "Marca",
}
MINIMO_DE_CASOS = 10
PARTE_MINIMA = 20.0  # % dos casos do tipo
RAZAO_MINIMA = 1.5
MAXIMO_DE_PADROES = 5  # as maiores causas: é o que a aba Causas mostra
TAMANHOS = {"explicacao": 400, "acao": 300, "responsavel": 60}
NUMERO_SOLTO = re.compile(r"(?<![\w-])\d+(?:[.,]\d+)?\s*%?(?![\w-])")


def valor(p: Pedido, dimensao: str) -> str | None:
    if dimensao == "regiao":
        return "Nordeste" if p.uf in NORDESTE else "Norte" if p.uf in NORTE else "demais regiões"
    return getattr(p, dimensao)


def _validos(pedidos: Sequence[Pedido]) -> list[Pedido]:
    return [p for p in pedidos if not p.alarme_falso]


def totais_por_tipo(pedidos: Sequence[Pedido]) -> dict[str, int]:
    return dict(Counter(p.tipo for p in _validos(pedidos)).most_common())


def riscos_por_tipo(pedidos: Sequence[Pedido], riscos: Mapping[str, float]) -> dict[str, float]:
    """O valor em risco de cada tipo de problema, para o agente ver onde está o dinheiro."""
    soma: Counter = Counter()
    for p in _validos(pedidos):
        soma[p.tipo] += riscos.get(p.order_id, 0.0)
    return {tipo: round(valor_total, 2) for tipo, valor_total in soma.items()}


def membros(pedidos: Sequence[Pedido], tipo: str, filtros: Mapping[str, str]) -> list[Pedido]:
    """Os pedidos do recorte: a mesma conta de `medir`, mas devolvendo quem são."""
    return [
        p for p in _validos(pedidos)
        if p.tipo == tipo and all(valor(p, d) == v for d, v in filtros.items())
    ]


def medir(pedidos: Sequence[Pedido], tipo: str, filtros: Mapping[str, str]) -> dict:
    """`casos` do recorte no tipo, `total` do tipo e a parte do recorte nos outros tipos."""
    do_tipo, resto = [], []
    for p in _validos(pedidos):
        if all(valor(p, d) is not None for d in filtros):  # só se compara quem tem a informação
            (do_tipo if p.tipo == tipo else resto).append(p)
    dentro = lambda grupo: sum(all(valor(p, d) == v for d, v in filtros.items()) for p in grupo)
    casos, fora = dentro(do_tipo), dentro(resto)
    parte = 100 * casos / len(do_tipo) if do_tipo else 0.0
    parte_nos_outros = 100 * fora / len(resto) if resto else 0.0
    return {
        "casos": casos,
        "total": len(do_tipo),
        "percentual": round(parte, 1),
        "percentual_nos_outros": round(parte_nos_outros, 1),
    }


def concentra(medida: Mapping) -> bool:
    return (
        medida["casos"] >= MINIMO_DE_CASOS
        and medida["percentual"] >= PARTE_MINIMA
        and medida["percentual"] >= RAZAO_MINIMA * medida["percentual_nos_outros"]
    )


def cruzar(pedidos: Sequence[Pedido], cruzamento: object, riscos: Mapping[str, float] | None = None) -> dict:
    """Os seis maiores grupos de um tipo por uma ou duas dimensões. Com `riscos`, cada grupo traz o valor em risco."""
    try:
        tipo, dimensoes = cruzamento["tipo"], list(dict.fromkeys(cruzamento["dimensoes"]))
    except (KeyError, TypeError):
        return {"erro": "Informe tipo e dimensoes."}
    if tipo not in rotulos.TIPOS or not 1 <= len(dimensoes) <= 2 or any(d not in DIMENSOES for d in dimensoes):
        return {"erro": "Use um tipo da lista e uma ou duas dimensões."}
    grupos = Counter(
        tuple(valor(p, d) for d in dimensoes) for p in _validos(pedidos) if p.tipo == tipo
    )
    linhas = []
    for valores, _ in grupos.most_common():
        if None in valores:
            continue
        filtros = dict(zip(dimensoes, valores))
        medida = medir(pedidos, tipo, filtros)
        em_risco = (
            {"valor_em_risco": round(sum(riscos.get(p.order_id, 0.0) for p in membros(pedidos, tipo, filtros)), 2)}
            if riscos is not None else {}
        )
        linhas.append({"grupo": list(valores), **medida, **em_risco, "e_padrao": concentra(medida)})
        if len(linhas) == 6:
            break
    return {"tipo": tipo, "dimensoes": dimensoes, "grupos": linhas}


def conferir(pedidos: Sequence[Pedido], registrados: object) -> tuple[list[dict], list[str]]:
    """Os padrões que o código confirma e, dos outros, o motivo da recusa."""
    if not isinstance(registrados, list):
        return [], ["padroes precisa ser uma lista"]
    aceitos, recusas, ocupados = [], [], set()
    if len(registrados) > MAXIMO_DE_PADROES:
        recusas.append(f"registre no máximo {MAXIMO_DE_PADROES} causas: fique com as maiores")
    for posicao, padrao in enumerate(registrados[:MAXIMO_DE_PADROES], start=1):
        try:
            tipo = padrao["tipo"]
            filtros = {f["dimensao"]: str(f["valor"]) for f in padrao["filtros"]}
            textos = {campo: padrao[campo].strip() for campo in TAMANHOS}
        except (KeyError, TypeError, AttributeError):
            recusas.append(f"padrão {posicao}: faltam campos")
            continue
        if tipo not in rotulos.TIPOS or not 1 <= len(filtros) <= 2 or any(d not in DIMENSOES for d in filtros):
            recusas.append(f"padrão {posicao}: use um tipo da lista e um ou dois filtros")
        elif not concentra(medir(pedidos, tipo, filtros)):
            recusas.append(f"padrão {posicao}: o recorte não se concentra o bastante; tire ou troque")
        elif any(not 0 < len(textos[c]) <= maximo for c, maximo in TAMANHOS.items()):
            recusas.append(f"padrão {posicao}: texto vazio ou longo demais")
        elif any(NUMERO_SOLTO.search(t) for t in textos.values()):
            recusas.append(f"padrão {posicao}: não escreva números nos textos")
        else:
            # Cada pedido conta em uma causa só: um recorte que repete pedidos de outro é recusado.
            ids = {p.order_id for p in membros(pedidos, tipo, filtros)}
            if ids & ocupados:
                recusas.append(f"padrão {posicao}: repete pedidos de outra causa; fique com o recorte mais simples")
            else:
                ocupados |= ids
                aceitos.append({"tipo": tipo, "filtros": filtros, **textos})
    return aceitos, recusas
