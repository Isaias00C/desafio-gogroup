from datetime import date

import pytest
from fastapi.testclient import TestClient

from consultas import Operacao
from fila import montar_fila
from main import app, calcular_operacao, obter_operacao
from risco import TIPOS_COM_REENVIO

client = TestClient(app)


@pytest.fixture
def com_fila(criar_pedido):
    tipos = [
        *sorted(TIPOS_COM_REENVIO),
        "rastreio_parado",
        "pagamento_pendente",
        "ruptura_pos_venda",
        "endereco_divergente",
        "atraso_entrega",
    ]
    pedidos = [
        criar_pedido(order_id=f"T{n}", customer_id=f"SEGREDO{n}", tipo=tipo, valor=50.0 + n)
        for n, tipo in enumerate(tipos)
    ]
    pedidos += [
        criar_pedido(
            order_id="NE", customer_id="SEGREDO98", tipo="atraso_entrega", dias_atraso=4, uf="BA",
            transportadora="Rota Express", cidade="Salvador", status="em_analise",
        ),
        criar_pedido(
            order_id="ENTREGUE", customer_id="SEGREDO99", tipo="atraso_entrega", dias_atraso=1,
            data_entrega=date(2026, 9, 9),
        ),
    ]
    fila = tuple(montar_fila(pedidos))
    app.dependency_overrides[obter_operacao] = lambda: Operacao(fila, {})
    yield fila
    app.dependency_overrides.clear()


def buscar(caminho: str, **parametros):
    resposta = client.get(caminho, params=parametros)
    assert resposta.status_code == 200
    assert "SEGREDO" not in resposta.text
    assert "customer_id" not in resposta.text
    return resposta.json()


def test_health():
    resposta = client.get("/api/health")

    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}


def test_sem_dados_responde_503_e_health_continua(monkeypatch, tmp_path):
    monkeypatch.setenv("DADOS_DIR", str(tmp_path))
    calcular_operacao.cache_clear()

    resposta = client.get("/api/resumo")

    assert resposta.status_code == 503
    assert "DADOS_DIR" in resposta.json()["detail"]
    assert client.get("/api/health").status_code == 200


def test_resumo(com_fila):
    corpo = buscar("/api/resumo")

    assert corpo["data_referencia"] == "2026-09-30"
    assert corpo["total_excecoes"] == 13
    assert corpo["alarmes_falsos"] == 1
    assert corpo["aguardando_aprovacao"] == len(TIPOS_COM_REENVIO)
    assert corpo["hoje"]["pedidos"] == 12  # sem o alarme falso
    assert corpo["hoje"]["ganho"] == 0  # cabe tudo num dia: a ordem não muda nada
    assert corpo["hoje"]["requer_aprovacao"] == len(TIPOS_COM_REENVIO)
    assert corpo["hoje"]["valor_pago_nossa_fila"] == corpo["hoje"]["valor_pago_ordem_chegada"]
    assert corpo["hoje"]["recuperavel_por_valor_pago"] == corpo["hoje"]["recuperavel_nossa_fila"]
    assert corpo["hoje"]["custo_acoes"] > 0
    assert corpo["faixa_hoje"]["minimo"] <= corpo["hoje"]["recuperavel_nossa_fila"] <= corpo["faixa_hoje"]["maximo"]


def test_lista_pagina_e_ordena(com_fila):
    corpo = buscar("/api/excecoes", pagina=2, por_pagina=5)
    assert (corpo["total"], corpo["pagina"], corpo["por_pagina"]) == (13, 2, 5)
    assert [i["posicao"] for i in corpo["itens"]] == [6, 7, 8, 9, 10]

    valores = [i["valor"] for i in buscar("/api/excecoes", ordenar="valor", direcao="desc")["itens"]]
    assert valores == sorted(valores, reverse=True)
    assert buscar("/api/excecoes", pagina=99)["itens"] == []


def test_lista_filtra_e_busca_sem_acento(com_fila):
    def ids(**parametros):
        return [i["order_id"] for i in buscar("/api/excecoes", **parametros)["itens"]]

    assert ids(uf="BA", transportadora="Rota Express", status="em_analise") == ["NE"]
    assert ids(busca="SALVÁDOR") == ["NE"]
    assert ids(busca="entreg") == ["ENTREGUE"]
    assert len(ids(busca="sao paulo")) == 12
    assert ids(decisao="avisar_cliente", tipo="atraso_entrega") == ["ENTREGUE"]
    enviados = {e.pedido.order_id for e in com_fila if e.envio_automatico}
    assert "NE" in enviados
    assert set(ids(tratar_hoje="false")) == enviados | {com_fila[-1].pedido.order_id}  # e o alarme falso
    assert ids(marca="Outra") == []


@pytest.mark.parametrize(
    "parametros", [{"por_pagina": 101}, {"pagina": 0}, {"ordenar": "cliente"}, {"direcao": "lado"}]
)
def test_lista_recusa_parametro_invalido(com_fila, parametros):
    assert client.get("/api/excecoes", params=parametros).status_code == 422


def test_filtros_da_maior_para_a_menor(com_fila):
    corpo = buscar("/api/excecoes/filtros")

    assert set(corpo) == {"tipo", "status", "marca", "transportadora", "uf", "decisao"}
    assert corpo["tipo"][0] == {"codigo": "atraso_entrega", "rotulo": "Atraso na entrega", "quantidade": 3}
    for opcoes in corpo.values():
        quantidades = [o["quantidade"] for o in opcoes]
        assert quantidades == sorted(quantidades, reverse=True)
        assert sum(quantidades) == 13


def test_detalhe_soma_a_composicao(com_fila):
    for excecao in com_fila:
        corpo = buscar(f"/api/excecoes/{excecao.pedido.order_id}")
        assert round(sum(c["valor"] for c in corpo["composicao_risco"]), 2) == corpo["valor_em_risco"]

    assert client.get("/api/excecoes/NAO_EXISTE").status_code == 404


def test_alarme_falso_vai_para_o_fim_nas_duas_direcoes(com_fila):
    for direcao in ("asc", "desc"):
        ultimo = buscar("/api/excecoes", direcao=direcao)["itens"][-1]
        assert (ultimo["alarme_falso"], ultimo["posicao"], ultimo["tratar_hoje"]) == (True, None, False)


def test_detalhe_traz_opcoes_causa_e_alerta(com_fila):
    corpo = buscar("/api/excecoes/NE")
    assert corpo["causa_provavel"] == {"codigo": "rota_express_nordeste", "titulo": "Rota Express no Nordeste"}
    assert "outra transportadora" in corpo["alerta"]
    assert [o["codigo"] for o in corpo["opcoes"]] == ["cobrar_transportadora"]
    assert corpo["custo_acao"] == 0
    assert corpo["investigacao"] is None

    devolvido = next(e for e in com_fila if e.pedido.tipo == "devolvido_transportadora")
    corpo = buscar(f"/api/excecoes/{devolvido.pedido.order_id}")
    assert corpo["causa_provavel"] is None
    assert "Confirme o endereço" in corpo["alerta"]
    assert {o["codigo"]: o["requer_aprovacao"] for o in corpo["opcoes"]} == {"reenviar": True, "reembolsar": True}


def test_decisoes_fecham_com_o_total(com_fila):
    corpo = buscar("/api/decisoes")

    assert sum(d["quantidade"] for d in corpo["por_decisao"]) == 13
    assert sum(d["quantidade"] for t in corpo["por_tipo"] for d in t["decisoes"]) == 13
    assert sum(corpo["aprovacao"].values()) == 13
    assert corpo["origem"] == {"regra": 13, "ia": 0}


def test_impacto(com_fila):
    corpo = buscar("/api/impacto")

    assert corpo["curva"][-1]["pedidos"] == 12
    assert sum(t["nossa_fila"] for t in corpo["hoje_por_tipo"]) == 12
    assert sum(t["ordem_chegada"] for t in corpo["hoje_por_tipo"]) == 12


def test_causas_contam_cada_pedido_uma_vez(com_fila):
    corpo = buscar("/api/causas")
    casos = {c["codigo"]: (c["casos"], c["total"]) for c in corpo["causas"]}

    assert casos["rota_express_nordeste"] == (1, 3)  # dois atrasos reais e um rastreio parado
    assert casos["data_prometida_errada"] == (1, 3)
    assert sum(c["casos"] for c in corpo["causas"]) == 13
    assert sum(r["quantidade"] for r in corpo["resumo"].values()) == 13
    assert sum(r["valor_em_risco"] for r in corpo["resumo"].values()) == pytest.approx(
        buscar("/api/resumo")["valor_em_risco"]
    )


def test_premissas_tem_fonte_e_justificativa():
    premissas = buscar("/api/premissas")["premissas"]

    assert len({p["codigo"] for p in premissas}) == len(premissas)
    assert {p["fonte"] for p in premissas} == {"desafio", "nossa"}
    assert all(p["justificativa"] and p["valor"] for p in premissas)
