"""As rotas, e a garantia de que nenhuma devolve dado de pedido ou de cliente."""

import json
from datetime import date

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from main import (
    app, calcular_operacao, fila_da_ia, fila_da_regra, obter_investigacoes, obter_operacao, obter_padroes,
)
from repositories import briefing_json
from services.fila import montar_fila
from services.operacao import Operacao
from services.pedidos import Cliente
from services.risco import TIPOS_COM_REENVIO

client = TestClient(app)

ROTAS = [
    "/api/health", "/api/resumo", "/api/pendencias", "/api/liberados", "/api/acompanhamento",
    "/api/acompanhamento/casos", "/api/analises/andamento", "/api/analises", "/api/plano", "/api/politica",
    "/api/briefing",
    "/api/decisoes", "/api/corrida",
    "/api/limites", "/api/impacto", "/api/causas", "/api/premissas",
]
# Marcas que não podem aparecer em nenhuma resposta.
SEGREDOS = {
    "customer_id": "CLIENTESECRETO", "marca": "MARCASECRETA", "produto": "PRODUTOSECRETO", "sku": "SKUSECRETO",
    "cidade": "CIDADESECRETA", "uf": "ZZ", "transportadora": "TRANSPSECRETA", "cd": "CDSECRETO",
    "lote": "LOTESECRETO", "maquina": "MAQSECRETA",
}
CAMPOS_PROIBIDOS = {
    *SEGREDOS, "status", "turno", "data_pedido", "data_abertura", "data_entrega", "data_prometida_correta",
    "valor_pago", "texto", "assunto", "mensagem",
}


class _Achados:
    """O que a última investigação do agente gravou, sem ler arquivo."""

    def __init__(self, ultima=None):
        self._ultima = ultima

    def ultima(self):
        return self._ultima


@pytest.fixture
def com_fila(criar_pedido):
    tipos = [
        *sorted(TIPOS_COM_REENVIO),
        "rastreio_parado",
        "pagamento_pendente",
        "ruptura_pos_venda",
        "endereco_divergente",
        "atraso_entregue",
        "atraso_entrega",
    ]

    def novo(n, tipo, **campos):
        entregue = {"tipo": "atraso_entrega", "dias_atraso": 3, "data_entrega": date(2026, 8, 27)}
        return criar_pedido(**{
            **SEGREDOS,
            "order_id": f"T{n}",
            "customer_id": f"{SEGREDOS['customer_id']}{n}",
            "tipo": tipo,
            "valor": 4321.57 + n,
            "cliente": Cliente(n_pedidos=1, receita_acumulada=987.65),
            "data_pedido": date(2026, 8, 17),
            "data_abertura": date(2026, 8, 19),
            "prometida_sistema": date(2026, 8, 21),
            "prometida_correta": date(2026, 8, 24),
            **(entregue if tipo == "atraso_entregue" else {}),
            **campos,
        })

    pedidos = [novo(n, tipo) for n, tipo in enumerate(tipos)]
    pedidos += [novo(90, "extravio", dias_atraso=20), novo(91, "endereco_divergente", status="aguardando_cliente")]
    fila = tuple(montar_fila(pedidos))
    app.dependency_overrides[obter_operacao] = lambda: Operacao(fila, {})
    app.dependency_overrides[fila_da_ia] = fila_da_regra  # as contas das rotas, sem a camada da IA
    app.dependency_overrides[obter_padroes] = lambda: _Achados()  # sem investigação gravada
    obter_investigacoes.cache_clear()
    yield fila
    app.dependency_overrides.clear()
    obter_investigacoes.cache_clear()


def buscar(caminho: str, **parametros):
    resposta = client.get(caminho, params=parametros)
    assert resposta.status_code == 200
    return resposta.json()


def chaves(valor):
    if isinstance(valor, dict):
        for chave, dentro in valor.items():
            yield chave
            yield from chaves(dentro)
    elif isinstance(valor, list):
        for dentro in valor:
            yield from chaves(dentro)


def test_so_existem_estas_rotas():
    ao_vivo = "/api/pendencias/{order_id}/analise"
    esperadas = [*ROTAS[:3], "/api/pendencias/{order_id}", ao_vivo, *ROTAS[3:]]
    assert [r.path for r in app.routes if isinstance(r, APIRoute)] == esperadas
    # Só a análise ao vivo chama o modelo, e só ela não é GET.
    assert [r.path for r in app.routes if isinstance(r, APIRoute) and r.methods != {"GET"}] == [ao_vivo]


@pytest.mark.parametrize("rota", ["/api/excecoes", "/api/excecoes/T1", "/api/excecoes/filtros", "/api/envios"])
def test_rotas_com_dado_de_pedido_sairam(com_fila, rota):
    assert client.get(rota).status_code == 404
    assert client.post(f"{rota}/investigar").status_code == 404


@pytest.mark.parametrize("rota", ROTAS)
def test_nenhuma_resposta_traz_dado_de_pedido_ou_cliente(com_fila, rota):
    texto = client.get(rota, params={"por_pagina": 150}).text

    for segredo in SEGREDOS.values():
        assert segredo not in texto
    for pedido in (e.pedido for e in com_fila):
        assert str(pedido.valor) not in texto
        assert f"{pedido.valor:.2f}".replace(".", ",") not in texto
    for data in ("2026-08-17", "2026-08-19", "2026-08-21", "2026-08-24", "2026-08-27", "17/08", "19/08"):
        assert data not in texto
    if rota not in ("/api/premissas", "/api/health"):  # "valor" da premissa e "status" do servidor
        assert not CAMPOS_PROIBIDOS & set(chaves(json.loads(texto)))
    if rota not in ("/api/pendencias", "/api/acompanhamento", "/api/acompanhamento/casos"):
        assert not [e for e in com_fila if f'"{e.pedido.order_id}"' in texto]


@pytest.mark.parametrize("rota", ["/api/pendencias", "/api/acompanhamento"])
def test_por_pedido_so_o_codigo_e_o_que_foi_decidido(com_fila, rota):
    corpo = buscar(rota)

    if rota == "/api/pendencias":
        itens = corpo["itens"]
        campos = {
            "order_id", "tipo", "acao", "acao_rotulo", "motivo", "regra", "reserva_atraso", "outra_impressora",
            "revisao_ia", "analise_ia", "complexidade", "complexidade_origem", "do_plano",
        }
    else:
        itens = corpo["precisam_de_pessoa"]
        campos = {"order_id", "tipo", "acao", "acao_rotulo", "motivo", "regra", "desde_dia"}
    assert itens
    assert all(set(item) == campos for item in itens)


def test_health():
    assert buscar("/api/health") == {"status": "ok", "regras": "ok"}


@pytest.mark.parametrize("rota", [r for r in ROTAS if r not in ("/api/health", "/api/premissas", "/api/analises/andamento")])
def test_sem_dados_responde_503_e_health_continua(monkeypatch, tmp_path, rota):
    monkeypatch.setenv("DADOS_DIR", str(tmp_path))
    calcular_operacao.cache_clear()

    resposta = client.get(rota)

    assert resposta.status_code == 503
    assert "DADOS_DIR" in resposta.json()["detail"]
    assert client.get("/api/health").status_code == 200


def test_resumo(com_fila):
    corpo = buscar("/api/resumo")

    assert corpo["data_referencia"] == "2026-09-30"
    assert corpo["total_excecoes"] == 14
    assert corpo["alarmes_falsos"] == 1
    assert corpo["hoje"]["pedidos"] == 13  # sem o alarme falso
    assert corpo["hoje"]["ganho"] == 0  # cabe tudo num dia: a ordem não muda nada
    assert corpo["hoje"]["custo_acoes"] > 0
    assert corpo["faixa_hoje"]["minimo"] <= corpo["hoje"]["recuperavel_nossa_fila"] <= corpo["faixa_hoje"]["maximo"]
    envio = corpo["envio_automatico"]
    assert sum(f["quantidade"] for f in envio["por_faixa"]) == envio["enviados"] > 0


def test_pendencias_sao_o_dia_do_time_sem_o_que_o_agente_conduz(com_fila):
    corpo = buscar("/api/pendencias")
    da_pessoa = [e for e in com_fila if e.tratar_hoje]

    assert next(e for e in com_fila if e.pedido.order_id == "T91").vai_para_pessoa  # já esperava o cliente
    assert not [e for e in da_pessoa if e.acao_envio]
    assert [i["order_id"] for i in corpo["itens"]] == [e.pedido.order_id for e in da_pessoa]
    assert (corpo["total"], corpo["pagina"], corpo["por_pagina"]) == (len(da_pessoa), 1, 50)
    assert corpo["aprovar"] + corpo["assumir"] == len(da_pessoa)
    assert corpo["aprovar"] == sum(e.requer_aprovacao for e in da_pessoa) > 0
    for item in corpo["itens"]:
        assert (item["tipo"] == "aprovar") == ("aprovação" in item["motivo"])
        assert item["revisao_ia"] is None
    assert corpo["itens"][0]["reserva_atraso"] is True


def test_nenhum_caso_aparece_nas_pendencias_e_no_acompanhamento(com_fila):
    pendentes = {i["order_id"] for i in buscar("/api/pendencias", por_pagina=150)["itens"]}
    conduzidos = {e.pedido.order_id for e in com_fila if e.acao_envio}
    esperando = {i["order_id"] for i in buscar("/api/acompanhamento", por_pagina=150)["precisam_de_pessoa"]}

    assert esperando and esperando <= conduzidos
    assert not pendentes & conduzidos


def test_pendencias_filtra_e_pagina_sem_mudar_os_totais(com_fila):
    geral = buscar("/api/pendencias")
    aprovar = buscar("/api/pendencias", tipo="aprovar", pagina=2, por_pagina=2)

    assert aprovar["total"] == geral["aprovar"]
    assert (aprovar["aprovar"], aprovar["assumir"]) == (geral["aprovar"], geral["assumir"])
    assert aprovar["itens"] == [i for i in geral["itens"] if i["tipo"] == "aprovar"][2:4]
    assert buscar("/api/pendencias", tipo="assumir")["total"] == geral["assumir"]


@pytest.mark.parametrize("rota", ["/api/pendencias", "/api/acompanhamento"])
@pytest.mark.parametrize("parametros", [{"por_pagina": 151}, {"por_pagina": 0}, {"pagina": 0}])
def test_recusa_pagina_invalida(com_fila, rota, parametros):
    assert client.get(rota, params=parametros).status_code == 422


def test_acompanhamento_pagina_quem_precisa_de_pessoa(com_fila):
    geral = buscar("/api/acompanhamento")
    segunda = buscar("/api/acompanhamento", pagina=2, por_pagina=1)
    totais = geral["precisam_de_pessoa_total"]

    assert geral["simulado"] is True
    assert geral["total_casos"] == sum(e.acao_envio is not None for e in com_fila)
    assert totais["total"] == totais["aprovar"] + totais["assumir"] == len(geral["precisam_de_pessoa"])
    fim = geral["dias"][-1]
    assert (totais["aprovar"], totais["assumir"]) == (fim["aguardando_aprovacao"], fim["com_pessoa"])
    assert segunda["precisam_de_pessoa"] == geral["precisam_de_pessoa"][1:2]
    assert segunda["precisam_de_pessoa_total"] == totais


def test_casos_do_agente_completam_os_que_precisam_de_pessoa(com_fila):
    geral = buscar("/api/acompanhamento", por_pagina=150)
    atendidos = buscar("/api/acompanhamento/casos", por_pagina=150)
    ids = [i["order_id"] for i in atendidos["itens"]]
    com_pessoa = {i["order_id"] for i in geral["precisam_de_pessoa"]}
    conduzidos = [e.pedido.order_id for e in com_fila if e.acao_envio]

    assert "atendidos_pelo_agente" not in geral
    assert (atendidos["pagina"], atendidos["por_pagina"]) == (1, 150)
    assert atendidos["total"] == geral["total_casos"] - geral["precisam_de_pessoa_total"]["total"] == len(ids) > 0
    assert ids == [order_id for order_id in conduzidos if order_id not in com_pessoa]  # na ordem da fila
    campos = {"order_id", "acao", "acao_rotulo", "estado", "situacao_rotulo", "ultimo_passo_rotulo", "leitura"}
    assert all(set(i) == campos | {"execucao", "analise_ia"} and i["execucao"] is None for i in atendidos["itens"])
    assert atendidos["executados_pela_ia"] == 0


def test_casos_do_agente_paginados(com_fila):
    todos = buscar("/api/acompanhamento/casos", por_pagina=150)
    segunda = buscar("/api/acompanhamento/casos", pagina=2, por_pagina=1)

    assert segunda["total"] == todos["total"]
    assert segunda["itens"] == todos["itens"][1:2]
    assert client.get("/api/acompanhamento/casos", params={"por_pagina": 151}).status_code == 422
    assert client.get("/api/acompanhamento/casos", params={"pagina": 0}).status_code == 422


def test_briefing_do_codigo(com_fila, monkeypatch):
    monkeypatch.setattr(briefing_json, "ler_redacao", lambda: None)
    corpo = buscar("/api/briefing")

    assert corpo["autor"] == "regra"
    assert corpo["data_referencia"] == "2026-09-30"
    assert "não é tempo real" in corpo["origem_dados"]
    assert [i["pergunta"] for i in corpo["gestao"] + corpo["operador"]] == ["Destaque", "Destaque"]
    numeros, hoje = corpo["numeros"], buscar("/api/pendencias")
    assert [numeros["fazer"][c] for c in ("hoje", "aprovar", "assumir")] == [
        hoje["total"], hoje["aprovar"], hoje["assumir"],
    ]
    assert numeros["risco"]["perda_esperada"] == buscar("/api/resumo")["valor_em_risco"]
    assert numeros["feito"]["acompanhados"] == buscar("/api/acompanhamento")["total_casos"]
    assert len(numeros["risco"]["gargalos"]) <= 3
    assert any("alarme" not in frase and "no prazo" in frase for frase in corpo["qualidade"])


def test_decisoes_fecham_com_o_total(com_fila):
    corpo = buscar("/api/decisoes")

    assert sum(d["quantidade"] for d in corpo["por_decisao"]) == 14
    assert sum(d["quantidade"] for t in corpo["por_tipo"] for d in t["decisoes"]) == 14
    assert sum(corpo["aprovacao"].values()) == 14
    assert corpo["origem"] == {"regra": 14, "ia": 0}


def test_impacto(com_fila):
    corpo = buscar("/api/impacto")

    assert corpo["curva"][-1]["pedidos"] == 13
    assert sum(t["nossa_fila"] for t in corpo["hoje_por_tipo"]) == 13
    assert sum(t["ordem_chegada"] for t in corpo["hoje_por_tipo"]) == 13


def test_sem_investigacao_nao_ha_causa_e_tudo_fica_no_resto(com_fila):
    corpo = buscar("/api/causas")

    assert corpo["causas"] == [] and corpo["investigacao"] is None
    assert corpo["resumo"]["causas"] == {"quantidade": 0, "valor_em_risco": 0}
    assert corpo["resumo"]["resto"]["quantidade"] == 14
    assert corpo["resumo"]["resto"]["valor_em_risco"] == pytest.approx(buscar("/api/resumo")["valor_em_risco"])


def test_premissas_tem_fonte_e_justificativa():
    premissas = buscar("/api/premissas")["premissas"]

    assert len({p["codigo"] for p in premissas}) == len(premissas)
    assert {p["fonte"] for p in premissas} == {"desafio", "nossa"}
    assert all(p["justificativa"] and p["valor"] for p in premissas)
