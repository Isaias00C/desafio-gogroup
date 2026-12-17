"""Prazos em dias úteis, conforme a regra do negócio."""

from datetime import date, timedelta

HOJE = date(2026, 9, 30)
FERIADOS = frozenset({date(2026, 9, 7), date(2026, 10, 12)})
DIAS_SEPARACAO = 1


def dia_util(dia: date) -> bool:
    return dia.weekday() < 5 and dia not in FERIADOS


def somar_dias_uteis(inicio: date, quantidade: int) -> date:
    """Conta a partir do dia seguinte: o dia 1 é o primeiro dia útil depois de `inicio`."""
    dia = inicio
    while quantidade > 0:
        dia += timedelta(days=1)
        if dia_util(dia):
            quantidade -= 1
    return dia


def data_prometida(data_pedido: date, sla_dias_uteis: int) -> date:
    return somar_dias_uteis(data_pedido, DIAS_SEPARACAO + sla_dias_uteis)


def dias_uteis_de_atraso(prometida: date, entrega: date | None, hoje: date = HOJE) -> int:
    """Atraso até a entrega, ou até hoje se o pedido não chegou.

    Passou da data prometida, conta pelo menos 1: quem tinha prazo na sexta e recebeu
    no sábado recebeu atrasado, mesmo sem nenhum dia útil no meio.
    """
    fim = entrega or hoje
    if fim <= prometida:
        return 0
    corridos = (fim - prometida).days
    uteis = sum(dia_util(prometida + timedelta(days=n)) for n in range(1, corridos + 1))
    return max(1, uteis)
