"""A corrida até zerar a fila: a ordem de chegada contra o agente de IA mais o time, dia a dia.

O agente passa pela fila inteira no primeiro dia (Groq e, acabada a cota, Claude Haiku). No caso já
analisado vale o desfecho real; no que falta, é projeção: as travas de agora sobre a ação da regra.
O que as travas barram vai para o time.

A espera custa: num atraso sem entrega, a chance de cancelar sobe pela tabela do desafio até o dia em que
o caso é tratado, e essa diferença sai do valor recuperado.
"""

from collections.abc import Sequence
from itertools import count

from services import travas
from services.envio_automatico import atraso_longo_sem_entrega
from services.decisao import REQUER_APROVACAO
from services.fila import Excecao, atender_um_dia, na_fila, por_ordem_de_chegada, somar_recuperavel
from services.liberacao import excecoes_abertas
from services.prazos import HOJE, dias_uteis_de_atraso, somar_dias_uteis
from services.premissas import CAPACIDADE_DIA, MINUTOS_POR_TRATATIVA, PADRAO
from services.regras import Regras
from services.risco import TIPOS_DE_ATRASO, alto_valor, chance_cancelar_por_atraso, chance_de_desistir


def _separar(fila: Sequence[Excecao], regras: Regras) -> tuple[list[Excecao], list[Excecao], int]:
    """O que o agente resolve, o que vai para o time e quantos casos já têm análise."""
    abertas = excecoes_abertas(e.pedido for e in fila)
    casos = sorted(na_fila(fila), key=lambda e: e.ordem_valor)
    analisados = [e for e in casos if e.regra_pessoa != "aguardando_ia"]
    # O teto do dia já gasto pelo que foi analisado e passou.
    gasto = sum(e.custo_acao for e in analisados if e.liberado)
    agente, time = [], []
    for e in casos:
        if e.regra_pessoa != "aguardando_ia":
            barrado = bool(e.travas_ia)
        else:
            barrado = bool(travas.aplicar(
                e, e.decisao.acao, "alta", [], regras, abertas[e.pedido.customer_id], False, gasto
            ))
            if not barrado and e.decisao.acao in REQUER_APROVACAO:
                gasto = round(gasto + e.custo_acao, 2)
        (time if barrado else agente).append(e)
    return agente, time, len(analisados)


def _espera_pesa(e: Excecao) -> bool:
    """Atraso sem entrega: só nele a chance de cancelar cresce enquanto o caso espera."""
    p = e.pedido
    return p.tipo in TIPOS_DE_ATRASO and not p.entregue and not p.alarme_falso


def _chance_no_dia(e: Excecao, dia: int) -> float:
    """A chance de o cliente cancelar quando o caso é tratado no dia `dia`."""
    p = e.pedido
    if p.alarme_falso:
        return 0.0
    if not _espera_pesa(e):
        return chance_de_desistir(p, PADRAO)[0]
    return chance_cancelar_por_atraso(
        dias_uteis_de_atraso(p.prometida_correta, None, somar_dias_uteis(HOJE, dia - 1))
    )


def _perda_pela_espera(e: Excecao, dia: int) -> float:
    """O que se perde por tratar só no dia `dia` (o 1 é hoje). Nunca tira mais do que o caso recuperaria."""
    p = e.pedido
    if not _espera_pesa(e):
        return 0.0
    a_mais = _chance_no_dia(e, dia) - chance_cancelar_por_atraso(p.dias_atraso)
    return min(max(0.0, a_mais) * p.valor, max(0.0, e.valor_recuperavel))


def _somar_dia(anterior: dict, tratados: Sequence[Excecao], restam: int, dia: int) -> dict:
    perdido = sum(_perda_pela_espera(e, dia) for e in tratados)
    return {
        "tratados": anterior["tratados"] + len(tratados),
        "recuperado": round(anterior["recuperado"] + somar_recuperavel(tratados) - perdido, 2),
        "perdido": round(anterior["perdido"] + perdido, 2),
        "restam": restam,
        "em_risco": round(anterior["em_risco"] - sum(e.risco.total for e in tratados), 2),
    }


def _atrasados(casos: Sequence[Excecao]) -> list[Excecao]:
    """Sem entrega há mais de 10 dias úteis: a faixa de maior chance de cancelar."""
    return [e for e in casos if atraso_longo_sem_entrega(e.pedido) and not e.pedido.alarme_falso]


def _clientes_alto_valor(casos: Sequence[Excecao]) -> int:
    return len({e.pedido.customer_id for e in casos if alto_valor(e.pedido.cliente)})


def _lado(tratados_por_dia: Sequence[Sequence[Excecao]], do_time: int, custo_ia: float | None) -> dict:
    casos = sum(len(lote) for lote in tratados_por_dia)
    espera = sum(dia * len(lote) for dia, lote in enumerate(tratados_por_dia))  # o dia 1 é espera zero
    primeiro = tratados_por_dia[0] if tratados_por_dia else []
    return {
        "horas_time": round(do_time * MINUTOS_POR_TRATATIVA / 60, 1),
        "espera_media_dias": espera / max(1, casos),
        "atrasos_longos_dia1": len(_atrasados(primeiro)),
        "alto_valor_dia1": _clientes_alto_valor(primeiro),
        "custo_ia_usd": custo_ia,
    }


def correr(fila: Sequence[Excecao], regras: Regras, custo_ia_por_caso: float | None = None) -> dict:
    """A resposta de GET /api/corrida. Os totais de cada dia são acumulados."""
    agente, time, analisados = _separar(fila, regras)
    chegada = por_ordem_de_chegada(fila)
    em_risco = round(sum(e.risco.total for e in chegada), 2)
    por_dia = {"chegada": [], "agente": []}
    zero = {"tratados": 0, "recuperado": 0.0, "perdido": 0.0, "restam": 0, "em_risco": em_risco}
    chances = {"chegada": 0.0, "agente": 0.0}  # soma, caso a caso, no dia em que cada um é tratado
    antiga, nova, espera, dias = zero, zero, time, []
    for dia in count(1):
        lote = chegada[(dia - 1) * CAPACIDADE_DIA : dia * CAPACIDADE_DIA]
        antiga = _somar_dia(antiga, lote, max(0, len(chegada) - dia * CAPACIDADE_DIA), dia)
        do_time, espera = atender_um_dia(espera)
        tratados = [*(agente if dia == 1 else []), *do_time]
        nova = _somar_dia(nova, tratados, len(espera), dia)
        chances["chegada"] += sum(_chance_no_dia(e, dia) for e in lote)
        chances["agente"] += sum(_chance_no_dia(e, dia) for e in tratados)
        por_dia["chegada"].append(lote)
        por_dia["agente"].append(tratados)
        dias.append({"dia": dia, "chegada": antiga, "agente": nova})
        if not antiga["restam"] and not nova["restam"]:
            break
    return {
        "capacidade_dia": CAPACIDADE_DIA,
        "casos": len(chegada),
        "do_agente": len(agente),
        "do_time": len(time),
        "analisados": analisados,
        "dias_chegada": -(-len(chegada) // CAPACIDADE_DIA),
        "dias_agente": max(1, -(-len(time) // CAPACIDADE_DIA)),
        "atrasos_longos": len(_atrasados(chegada)),
        "clientes_alto_valor": _clientes_alto_valor(chegada),
        # A mesma ação em cada caso nos dois lados, então o gasto é o mesmo.
        "custo_acoes": round(sum(e.custo_acao for e in chegada), 2),
        "lados": {
            "chegada": _lado(por_dia["chegada"], len(chegada), 0.0),
            # O agente analisa a fila toda.
            "agente": _lado(
                por_dia["agente"], len(time),
                None if custo_ia_por_caso is None else round(custo_ia_por_caso * len(chegada), 4),
            ),
        },
        "chance_media": {lado: soma / max(1, len(chegada)) for lado, soma in chances.items()},
        "dias": dias,
    }
