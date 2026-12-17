from datetime import date

import pytest

import fila as modulo
from decisao import Decisao
from fila import comparar_hoje, curva, montar_fila, motivo, por_ordem_de_chegada, testar_cenarios as comparar_cenarios
from premissas import CENARIOS, Premissas


@pytest.fixture(autouse=True)
def capacidade_de_um_por_dia(monkeypatch):
    monkeypatch.setattr(modulo, "CAPACIDADE_DIA", 1)


def test_ordena_pelo_recuperavel_e_nao_pelo_risco(criar_pedido):
    # O atraso tem mais em risco, mas cobrar a transportadora recupera uma parte menor.
    atraso = criar_pedido(order_id="ATRASO", customer_id="A", tipo="atraso_entrega", dias_atraso=20, valor=200.0)
    extravio = criar_pedido(order_id="EXTRAVIO", customer_id="B")

    primeiro, segundo = montar_fila([atraso, extravio])

    assert primeiro.pedido.order_id == "EXTRAVIO"
    assert primeiro.risco.total < segundo.risco.total
    assert (primeiro.posicao, primeiro.tratar_hoje) == (1, True)
    assert (segundo.posicao, segundo.tratar_hoje) == (2, False)


def test_empate_nao_depende_da_ordem_do_arquivo(criar_pedido):
    a = criar_pedido(order_id="T1", customer_id="A")
    b = criar_pedido(order_id="T2", customer_id="B")

    for pedidos in ([a, b], [b, a]):
        fila = montar_fila(pedidos)
        assert [e.pedido.order_id for e in fila] == ["T1", "T2"]
        assert [e.pedido.order_id for e in por_ordem_de_chegada(fila)] == ["T1", "T2"]


def test_compara_com_a_chegada_na_mesma_capacidade(criar_pedido):
    antigo = criar_pedido(order_id="ANTIGO", customer_id="A", data_abertura=date(2026, 8, 5), valor=50.0)
    novo = criar_pedido(order_id="NOVO", customer_id="B", data_abertura=date(2026, 9, 5), valor=300.0)
    fila = montar_fila([antigo, novo])
    valor = {e.pedido.order_id: e.valor_recuperavel for e in fila}

    assert comparar_hoje(fila) == {
        "nossa_fila": valor["NOVO"],
        "ordem_chegada": valor["ANTIGO"],
        "ganho": round(valor["NOVO"] - valor["ANTIGO"], 2),
    }
    pontos = curva(fila)
    assert [p["pedidos"] for p in pontos] == [1, 2]
    assert pontos[-1]["nossa_fila"] == pontos[-1]["ordem_chegada"]


def test_reembolsa_quando_reenviar_custa_mais(criar_pedido):
    [barato] = montar_fila([criar_pedido(valor=12.0)])
    [caro] = montar_fila([criar_pedido(valor=100.0)])

    assert barato.decisao.acao == "reembolsar"  # reenviar custaria 12,88
    assert caro.decisao.acao == "reenviar"
    assert barato.decisao.origem == caro.decisao.origem == "regra"


def test_motivo_traz_custo_e_valor_em_formato_brasileiro(criar_pedido):
    [excecao] = montar_fila([criar_pedido()])

    assert motivo(excecao) == (
        "Pedido extraviado; reenviar custa R$ 34,00, menos que reembolsar (R$ 100,00). "
        "1º da fila: recupera R$ 28,91, um dos maiores valores, por isso entra hoje."
    )


def test_outro_decisor_escolhe_a_acao_mas_nao_o_valor(criar_pedido):
    def decisor(pedido, risco, opcoes):
        return Decisao("reembolsar", "ia", "Escolha do teste")

    [excecao] = montar_fila([criar_pedido()], decisor=decisor)

    assert excecao.decisao.origem == "ia"
    assert excecao.valor_recuperavel == -37.09


def test_recusa_acao_que_nao_esta_nas_opcoes(criar_pedido):
    def decisor(pedido, risco, opcoes):
        return Decisao("lembrar_pagamento", "ia", "Ação inválida")

    with pytest.raises(ValueError, match="lembrar_pagamento"):
        montar_fila([criar_pedido()], decisor=decisor)


def test_cenario_padrao_repete_a_comparacao_de_hoje(criar_pedido):
    fila = montar_fila([
        criar_pedido(order_id="T1", customer_id="A", valor=40.0, data_abertura=date(2026, 8, 5)),
        criar_pedido(order_id="T2", customer_id="B"),
    ])
    cenarios = comparar_cenarios(fila)

    assert {k: cenarios[0][k] for k in ("nossa_fila", "ordem_chegada", "ganho")} == comparar_hoje(fila)


def test_alarme_falso_fica_fora_da_fila_e_da_comparacao(criar_pedido):
    alarme = criar_pedido(
        order_id="ALARME", customer_id="A", tipo="atraso_entrega", dias_atraso=0, data_abertura=date(2026, 8, 1)
    )
    real = criar_pedido(order_id="REAL", customer_id="B")
    fila = montar_fila([alarme, real])

    assert [(e.pedido.order_id, e.posicao, e.tratar_hoje) for e in fila] == [
        ("REAL", 1, True),
        ("ALARME", None, False),
    ]
    assert [e.pedido.order_id for e in por_ordem_de_chegada(fila)] == ["REAL"]
    assert [p["pedidos"] for p in curva(fila)] == [1]
    assert "encerrados em lote" in motivo(fila[1])


def test_acao_que_custa_mais_do_que_evita_continua_negativa(criar_pedido):
    pedido = criar_pedido(tipo="atraso_entrega", dias_atraso=2, data_entrega=date(2026, 9, 10))
    [excecao] = montar_fila([pedido])

    assert excecao.valor_recuperavel == -6.23  # 30% x 9,24 - 9
    assert "tratar custa R$ 6,23 a mais do que recupera, por isso fica no fim" in motivo(excecao)


def test_cenarios_nao_se_contradizem():
    nomes = [c.nome for c in CENARIOS]
    menos = CENARIOS[nomes.index("Menos desistências")].premissas

    assert menos == Premissas(chance_desistencia=0.20)
    assert CENARIOS[nomes.index("Pessimista")].premissas.chance_desistencia == Premissas().chance_desistencia
