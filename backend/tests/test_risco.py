from datetime import date

import pytest

from services.pedidos import Cliente
from services.premissas import Premissas
from services.risco import (
    acoes_possiveis,
    avaliar_acao,
    calcular_risco,
    chance_cancelar_por_atraso,
    contar_excecoes_por_cliente,
)

P = Premissas()
ENTREGA = date(2026, 9, 20)


@pytest.mark.parametrize(
    ("dias", "chance"),
    [(0, 0), (1, 0.04), (2, 0.04), (3, 0.10), (5, 0.10), (6, 0.22), (10, 0.22), (11, 0.40), (40, 0.40)],
)
def test_limites_das_faixas_de_atraso(dias, chance):
    assert chance_cancelar_por_atraso(dias) == chance


def test_extravio_soma_reembolso_ou_reenvio_sem_contar_os_dois(criar_pedido):
    risco = calcular_risco(criar_pedido(), 1, P)

    assert risco.cancelamento == 40.0  # 40% de 100
    assert risco.reenvio == 20.4  # 60% de (24 + 10)
    assert risco.atendimento == 9.0
    assert risco.recompra == 9.24  # 28% x 50% x (100 x 76% - 10)
    assert risco.total == 78.64


def test_recuperavel_desconta_o_custo_da_acao(criar_pedido):
    pedido = criar_pedido()
    risco = calcular_risco(pedido, 1, P)

    assert avaliar_acao(pedido, risco, "reenviar", P).valor_recuperavel == 28.91  # 80% x 78,64 - 34
    assert avaliar_acao(pedido, risco, "reembolsar", P).valor_recuperavel == -37.09


def test_atraso_nao_entregue_usa_a_tabela(criar_pedido):
    risco = calcular_risco(criar_pedido(tipo="atraso_entrega", dias_atraso=3), 1, P)

    assert risco.cancelamento == 10.0
    assert risco.reenvio == 0
    assert risco.atendimento == 0.9


def test_atraso_ja_entregue_so_perde_recompra(criar_pedido):
    pedido = criar_pedido(tipo="atraso_entrega", dias_atraso=12, data_entrega=ENTREGA)
    risco = calcular_risco(pedido, 1, P)

    assert risco.total == risco.recompra == 9.24
    assert acoes_possiveis(pedido) == ["avisar_cliente"]


def test_tabela_de_atraso_nao_muda_o_risco_dos_outros_tipos(criar_pedido):
    for tipo in ("extravio", "ruptura_pos_venda", "endereco_divergente", "falha_personalizacao"):
        no_prazo = calcular_risco(criar_pedido(tipo=tipo, dias_atraso=0), 1, P)
        atrasado = calcular_risco(criar_pedido(tipo=tipo, dias_atraso=20), 1, P)
        assert no_prazo == atrasado


def test_alarme_falso_nao_tem_risco(criar_pedido):
    pedido = criar_pedido(tipo="atraso_entrega", dias_atraso=0)

    assert pedido.alarme_falso
    assert calcular_risco(pedido, 1, P).total == 0
    assert acoes_possiveis(pedido) == ["encerrar_alarme_falso"]


def test_so_atraso_na_entrega_pode_ser_alarme_falso(criar_pedido):
    assert not criar_pedido(tipo="rastreio_parado", dias_atraso=0).alarme_falso


def test_pagamento_pendente_perde_a_margem_e_nao_o_valor(criar_pedido):
    risco = calcular_risco(criar_pedido(tipo="pagamento_pendente"), 1, P)

    assert risco.total == risco.cancelamento == 26.4  # 40% x (76 - 10)


def test_item_faltante_afeta_um_item_contando_o_brinde(criar_pedido):
    risco = calcular_risco(criar_pedido(tipo="item_faltante", qtd_itens=3, brinde=True), 1, P)

    assert risco.cancelamento == 10.0  # 40% de 100 / 4


def test_cliente_acima_de_1500_perde_mais_recompra(criar_pedido):
    no_limite = criar_pedido(cliente=Cliente(15, 1500.0))
    acima = criar_pedido(cliente=Cliente(15, 1500.01))

    assert calcular_risco(no_limite, 1, P).recompra == 9.24
    assert calcular_risco(acima, 1, P).recompra == 23.1


def test_recompra_se_divide_entre_as_excecoes_reais_do_cliente(criar_pedido):
    pedidos = [
        criar_pedido(),
        criar_pedido(order_id="T2"),
        criar_pedido(order_id="T3", tipo="pagamento_pendente"),
        criar_pedido(order_id="T4", tipo="atraso_entrega", dias_atraso=0),
    ]

    assert contar_excecoes_por_cliente(pedidos)["C1"] == 2
    assert calcular_risco(pedidos[0], 2, P).recompra == 4.62


@pytest.mark.parametrize(
    ("tipo", "acao", "custo"),
    [
        ("ruptura_pos_venda", "avisar_cliente", 9.0),
        ("endereco_divergente", "confirmar_endereco", 9.0),
        ("pagamento_pendente", "lembrar_pagamento", 9.0),
        ("rastreio_parado", "cobrar_transportadora", 0.0),
        ("extravio", "reenviar", 34.0),
    ],
)
def test_so_contato_com_cliente_custa_9_reais(criar_pedido, tipo, acao, custo):
    pedido = criar_pedido(tipo=tipo)
    assert avaliar_acao(pedido, calcular_risco(pedido, 1, P), acao, P).custo == custo


@pytest.mark.parametrize("tipo", ["atraso_entrega", "rastreio_parado"])
def test_reenviar_vira_opcao_so_acima_de_10_dias_sem_entrega(criar_pedido, tipo):
    cobrar = ["cobrar_transportadora"]

    assert acoes_possiveis(criar_pedido(tipo=tipo, dias_atraso=10)) == cobrar
    assert acoes_possiveis(criar_pedido(tipo=tipo, dias_atraso=11)) == [*cobrar, "reenviar"]
    assert acoes_possiveis(criar_pedido(tipo=tipo, dias_atraso=11, data_entrega=ENTREGA)) == ["avisar_cliente"]
