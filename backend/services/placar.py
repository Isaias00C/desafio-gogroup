"""O placar: quanto cada jeito de decidir recupera, contando que um problema pode se repetir no reenvio.

Os dados não dizem o que aconteceu depois de um reenvio. A chance de repetir é nossa, igual para todos os lados,
e por isso aparece em faixas, nunca num número só. Quem está sujeito a repetir vem de `causas.DE_PROCESSO`, uma
lista escrita por nós antes, que a IA não vê: se ela deixar passar uma causa, perde pontos aqui.
"""

from collections.abc import Callable, Mapping, Sequence

from services import politica as da_ia
from services.causas import causa_do_pedido
from services.fila import Excecao
from services.premissas import CHANCES_DE_REPETIR, PADRAO

# O cuidado que evita a repetição de cada causa da lista de referência.
EVITA = {
    "rota_express_nordeste": "outra_transportadora",
    "carga_norte": "outra_transportadora",
    "cd2_noite": "conferir_itens",
    "impressora_imp_02": "outra_impressora",
    "lote_l2607_b": "outro_lote",
}
# O que o sistema já fazia por regra escrita à mão: trocar a impressora e não mandar o lote bloqueado sozinho.
CUIDADOS_DE_HOJE = {"impressora_imp_02": ("outra_impressora",), "lote_l2607_b": ("outro_lote",)}

Escolha = tuple[str, tuple[str, ...], float]  # ação, cuidados e custo


def pode_repetir(e: Excecao, acao: str, cuidados: Sequence[str]) -> bool:
    causa = causa_do_pedido(e.pedido) if acao in da_ia.REENVIOS else None
    return causa is not None and causa.codigo in EVITA and EVITA[causa.codigo] not in cuidados


def valor(e: Excecao, escolha: Escolha | None, chance: float) -> float:
    """O valor recuperável, com a chance de o problema se repetir. Sem escolha, nada foi feito."""
    if escolha is None:
        return 0.0
    acao, cuidados, custo = escolha
    funciona = PADRAO.eficacia(acao) * (1 - chance if pode_repetir(e, acao, cuidados) else 1)
    return funciona * e.risco.total - custo


def pela_regra(e: Excecao) -> Escolha:
    return e.decisao.acao, (), e.custo_acao


def pela_regra_de_hoje(e: Excecao) -> Escolha:
    causa = causa_do_pedido(e.pedido)
    return e.decisao.acao, CUIDADOS_DE_HOJE.get(causa.codigo, ()) if causa else (), e.custo_acao


def pela_politica(politica: Mapping | None) -> Callable[[Excecao], Escolha | None]:
    def escolher(e: Excecao) -> Escolha | None:
        pronto = da_ia.preparar(e, politica)
        if pronto is None:
            return None
        ajustada, acao, cuidados, _ = pronto
        return acao, cuidados, next(o.custo for o in ajustada.opcoes if o.acao == acao)

    return escolher


def comparar(fila: Sequence[Excecao], politica: Mapping | None) -> dict:
    """`fila` é a da regra. Os três lados tratam a fila inteira, sem limite de capacidade."""
    lados = {"regra": pela_regra, "regra_com_cuidados": pela_regra_de_hoje, "ia": pela_politica(politica)}
    escolhas = {nome: [(e, f(e)) for e in fila] for nome, f in lados.items()}

    def somar(nome: str, chance: float) -> float:
        return round(sum(valor(e, escolha, chance) for e, escolha in escolhas[nome]), 2)

    return {
        "faixas": [{"chance": c, **{nome: somar(nome, c) for nome in lados}} for c in CHANCES_DE_REPETIR],
        # A chance a partir da qual a IA passa cada lado. Zero: já ganha sem repetição. None: não passa.
        "ganha_a_partir_de": {
            nome: _virada(somar(nome, 0.0), somar(nome, 1.0), somar("ia", 0.0), somar("ia", 1.0))
            for nome in ("regra", "regra_com_cuidados")
        },
        "sujeitos_a_repetir": {
            nome: sum(esc is not None and pode_repetir(e, esc[0], esc[1]) for e, esc in lista)
            for nome, lista in escolhas.items()
        },
        "acoes_diferentes": sum(
            esc is not None and esc[0] != e.decisao.acao for e, esc in escolhas["ia"]
        ),
        "com_cuidado": sum(bool(esc and esc[1]) for _, esc in escolhas["ia"]),
        "cobertos": sum(esc is not None for _, esc in escolhas["ia"]),
        "total": len(fila),
    }


def _virada(outro_0: float, outro_1: float, ia_0: float, ia_1: float) -> float | None:
    """As somas são retas na chance: basta achar onde se cruzam."""
    na_origem, no_fim = ia_0 - outro_0, ia_1 - outro_1
    if na_origem >= 0:
        return 0.0
    return round(na_origem / (na_origem - no_fim), 4) if no_fim > 0 else None
