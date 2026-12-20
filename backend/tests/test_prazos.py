from datetime import date

import pytest

from services.prazos import data_prometida, dias_uteis_de_atraso


@pytest.mark.parametrize("dia_do_pedido", [4, 5, 6])  # sexta, sábado e domingo
def test_pedido_de_sexta_a_domingo_comeca_no_mesmo_dia_util(dia_do_pedido):
    # Segunda, 07/09, é feriado: o dia 1 é terça, 08/09, e o SLA de 2 dias termina na quinta.
    assert data_prometida(date(2026, 9, dia_do_pedido), 2) == date(2026, 9, 10)


def test_segunda_comum_e_o_dia_1_do_pedido_de_sexta():
    assert data_prometida(date(2026, 8, 14), 0) == date(2026, 8, 17)


def test_prazo_pula_o_fim_de_semana():
    # Quarta: separação na quinta, depois sexta, segunda e terça.
    assert data_prometida(date(2026, 8, 19), 3) == date(2026, 8, 25)


def test_prazo_pula_o_feriado_de_outubro():
    assert data_prometida(date(2026, 10, 8), 1) == date(2026, 10, 13)


def test_entrega_na_data_prometida_ou_antes_nao_tem_atraso():
    assert dias_uteis_de_atraso(date(2026, 9, 11), date(2026, 9, 11)) == 0
    assert dias_uteis_de_atraso(date(2026, 9, 11), date(2026, 9, 9)) == 0


def test_atraso_nao_conta_fim_de_semana_nem_feriado():
    # De sexta, 04/09, a terça, 08/09: só a terça é útil.
    assert dias_uteis_de_atraso(date(2026, 9, 4), date(2026, 9, 8)) == 1


def test_entrega_no_fim_de_semana_seguinte_ao_prazo_conta_um_dia():
    assert dias_uteis_de_atraso(date(2026, 9, 11), date(2026, 9, 12)) == 1


def test_sem_entrega_conta_ate_30_de_setembro():
    assert dias_uteis_de_atraso(date(2026, 9, 25), None) == 3
    assert dias_uteis_de_atraso(date(2026, 9, 30), None) == 0
