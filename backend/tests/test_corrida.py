from datetime import date

import pytest

from services.corrida import correr
from services.fila import montar_fila
from services.fila_da_ia import aplicar
from services.regras import carregar_regras


def decididas(pedidos, acao, do_agente):
    """Os `do_agente` primeiros passaram nas travas; o resto a IA mandou para o time."""
    vista = {"acao": acao, "justificativa": "", "como": "mensagem"}
    barrada = {"situacao": "precisa_de_voce", "travas": [{"codigo": "risco_alto"}]}
    return {
        p.order_id: {**vista, **({"situacao": "passou", "travas": []} if i < do_agente else barrada)}
        for i, p in enumerate(pedidos)
    }


def test_corrida_ate_zerar(criar_pedido):
    regras = carregar_regras()
    pedidos = [criar_pedido(order_id=f"C{i}", customer_id=f"X{i}", valor=80.0 + i) for i in range(400)]
    fila = aplicar(tuple(montar_fila(pedidos)), decididas(pedidos, "reenviar", 250), regras)

    corpo = correr(fila)

    ultimo = corpo["dias"][-1]
    assert corpo["do_agente"] + corpo["do_time"] == corpo["casos"] == 400
    assert (corpo["analisados"], corpo["do_agente"], corpo["dias_agente"]) == (400, 250, 1)
    assert corpo["dias_chegada"] == 3 >= corpo["dias_agente"]
    assert ultimo["chegada"]["tratados"] == ultimo["agente"]["tratados"] == 400
    assert ultimo["chegada"]["recuperado"] == ultimo["agente"]["recuperado"]
    assert ultimo["chegada"]["restam"] == ultimo["agente"]["restam"] == 0
    chegada, agente = corpo["lados"]["chegada"], corpo["lados"]["agente"]
    assert chegada["horas_time"] == 80  # 400 casos de 12 minutos
    assert agente["horas_time"] == round(corpo["do_time"] / 5, 1)
    assert chegada["espera_media_dias"] == pytest.approx((150 * 1 + 100 * 2) / 400)
    assert agente["espera_media_dias"] < chegada["espera_media_dias"]
    assert agente["custo_ia_usd"] is None and chegada["custo_ia_usd"] == 0
    assert correr(fila, 0.001)["lados"]["agente"]["custo_ia_usd"] == pytest.approx(0.4)
    assert ultimo["chegada"]["em_risco"] == ultimo["agente"]["em_risco"] == pytest.approx(0, abs=0.01)
    assert corpo["dias"][0]["chegada"]["em_risco"] > corpo["dias"][0]["agente"]["em_risco"]


def test_alarme_falso_confirmado_conta_no_total_e_nos_analisados_mas_nao_na_corrida(criar_pedido):
    regras = carregar_regras()
    falsos = [criar_pedido(order_id=f"F{i}", customer_id=f"Y{i}", tipo="atraso_entrega") for i in range(2)]
    encerrado = {
        "F0": {"situacao": "passou", "como": "encerramento", "acao": "encerrar_alarme_falso", "justificativa": "", "travas": []}
    }
    fila = aplicar(tuple(montar_fila([criar_pedido(order_id="C1"), *falsos])), encerrado, regras)

    corpo = correr(fila)

    # F1 ainda aguarda o agente: continua na fila.
    assert [corpo[c] for c in ("total", "encerrados", "casos", "analisados")] == [3, 1, 2, 1]
    assert corpo["do_agente"] + corpo["do_time"] == corpo["casos"]


def test_espera_desconta_so_os_atrasos_sem_entrega(criar_pedido):
    regras = carregar_regras()
    atrasos = [
        criar_pedido(order_id=f"A{i}", customer_id=f"X{i}", tipo="atraso_entrega", dias_atraso=2,
                     prometida_correta=date(2026, 9, 28), valor=500.0)
        for i in range(400)
    ]
    fila = aplicar(tuple(montar_fila(atrasos)), decididas(atrasos, "cobrar_transportadora", 300), regras)

    corpo = correr(fila)
    ultimo = corpo["dias"][-1]
    assert corpo["chance_media"]["chegada"] > corpo["chance_media"]["agente"] > 0
    assert corpo["atrasos_longos"] == 0 == corpo["lados"]["agente"]["atrasos_longos_dia1"]

    antiga, nova = ultimo["chegada"], ultimo["agente"]
    assert antiga["perdido"] > nova["perdido"] >= 0
    total = sum(e.valor_recuperavel for e in fila)
    assert antiga["recuperado"] + antiga["perdido"] == pytest.approx(total)
    assert nova["recuperado"] + nova["perdido"] == pytest.approx(total)
