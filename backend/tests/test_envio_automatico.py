from datetime import date

import pytest
from fastapi.testclient import TestClient

from main import app, fila_da_ia, fila_da_regra, obter_investigacoes, obter_operacao
from services import fila as modulo_fila
from services import respostas
from services.operacao import Operacao
from services.pedidos import Cliente

client = TestClient(app)
pytestmark = pytest.mark.usefixtures("sem_liberacao")



@pytest.fixture(autouse=True)
def capacidade_de_dois_por_dia(monkeypatch):
    monkeypatch.setattr(modulo_fila, "CAPACIDADE_DIA", 2)
    monkeypatch.setattr(respostas, "CAPACIDADE_DIA", 2)


@pytest.fixture
def pedidos(criar_pedido):
    atraso = {"tipo": "atraso_entrega"}
    campos = [
        {**atraso, "order_id": "ENVIA", "dias_atraso": 8, "valor": 2000.0, "data_abertura": date(2026, 9, 20)},
        {"order_id": "ENVIA2", "tipo": "rastreio_parado", "dias_atraso": 3, "data_abertura": date(2026, 8, 3)},
        {**atraso, "order_id": "PESSOA", "dias_atraso": 4, "status": "aguardando_transportadora"},
        {"order_id": "EXTRAVIO", "valor": 300.0, "data_abertura": date(2026, 9, 1)},
        {"order_id": "EXTRAVIO2", "data_abertura": date(2026, 9, 12)},
        {"order_id": "ENDERECO", "tipo": "endereco_divergente", "data_abertura": date(2026, 8, 5)},
        {**atraso, "order_id": "ENTREGUE", "dias_atraso": 1, "data_entrega": date(2026, 9, 9)},
        {**atraso, "order_id": "ALARME", "dias_atraso": 0, "data_abertura": date(2026, 8, 1)},
    ]
    return [criar_pedido(customer_id=f"SEGREDO{n}", **c) for n, c in enumerate(campos)]


@pytest.fixture
def fila(pedidos):
    montada = tuple(modulo_fila.montar_fila(pedidos))
    app.dependency_overrides[obter_operacao] = lambda: Operacao(montada, {})
    app.dependency_overrides[fila_da_ia] = fila_da_regra  # sem a camada da IA
    obter_investigacoes.cache_clear()
    yield montada
    app.dependency_overrides.clear()
    obter_investigacoes.cache_clear()


def buscar(caminho: str, **parametros):
    resposta = client.get(caminho, params=parametros)
    assert resposta.status_code == 200
    assert "SEGREDO" not in resposta.text
    return resposta.json()


def por_id(fila):
    return {e.pedido.order_id: e for e in fila}


def soma(fila, *ids):
    return round(sum(por_id(fila)[i].valor_recuperavel for i in ids), 2)


def test_sai_sozinho_o_que_nao_precisa_de_aprovacao_e_tem_valor(fila):
    assert {e.pedido.order_id for e in fila if e.envio_automatico} == {"ENVIA", "ENVIA2", "ENDERECO"}
    assert [e.pedido.order_id for e in fila if e.vai_para_pessoa] == ["PESSOA"]


@pytest.mark.parametrize(
    "campos",
    [
        {"tipo": "atraso_entrega", "dias_atraso": 0},  # alarme falso
        {"tipo": "atraso_entrega", "dias_atraso": 3, "data_entrega": date(2026, 9, 20)},  # avisar custa mais
        {"tipo": "extravio"},  # precisa de aprovação
        # Cliente de alto valor: reenviar recupera mais do que cobrar.
        {"tipo": "atraso_entrega", "dias_atraso": 15, "cliente": Cliente(n_pedidos=1, receita_acumulada=2000.0)},
    ],
)
def test_quem_nao_e_candidato_nao_sai_nem_vai_para_a_pessoa(criar_pedido, campos):
    for status in ("aberta", "aguardando_transportadora", "aguardando_cliente"):
        [excecao] = modulo_fila.montar_fila([criar_pedido(status=status, **campos)])

        assert (excecao.envio_automatico, excecao.vai_para_pessoa, excecao.acao_envio) == (False, False, None)


def test_lista_do_time_pula_os_enviados_sem_mudar_a_posicao(fila):
    ordenada = modulo_fila.na_fila(fila)
    assert [e.posicao for e in ordenada] == list(range(1, 8))

    esperados = [e.pedido.order_id for e in ordenada if not e.envio_automatico][:2]
    assert [e.pedido.order_id for e in fila if e.tratar_hoje] == esperados
    hoje = buscar("/api/pendencias")["itens"]
    assert [i["order_id"] for i in hoje] == esperados


@pytest.mark.parametrize(
    ("dias", "faixa"),
    [
        (0, "sem_atraso"), (1, "de_1_a_2"), (2, "de_1_a_2"), (3, "de_3_a_5"), (5, "de_3_a_5"),
        (6, "de_6_a_10"), (10, "de_6_a_10"), (11, "mais_de_10"),
    ],
)
def test_limites_das_faixas_de_atraso(dias, faixa):
    assert respostas.faixa_de_atraso(dias) == faixa


def test_resumo_separa_o_sem_envio_do_com_envio(fila):
    resumo = buscar("/api/resumo")
    envio = resumo["envio_automatico"]
    primeiros = [e.pedido.order_id for e in modulo_fila.na_fila(fila)[:2]]
    time = [e.pedido.order_id for e in fila if e.tratar_hoje]

    assert set(primeiros) & {"ENVIA", "ENVIA2"}  # "sem envio" continua contando quem seria enviado
    assert resumo["hoje"]["pedidos"] == 2
    assert resumo["hoje"]["recuperavel_nossa_fila"] == soma(fila, *primeiros)
    assert resumo["dias_de_fila"] == 3.5
    assert envio == {
        "enviados": 3,
        "para_pessoa": 1,
        "recuperavel_em_espera": soma(fila, "PESSOA"),
        "liberados_hoje": 0,
        "gasto_hoje": 0,
        "recuperavel_liberado_hoje": 0,
        "recuperavel_automatico": soma(fila, "ENVIA", "ENVIA2", "ENDERECO"),
        "recuperavel_time": soma(fila, *time),
        "recuperavel_hoje": soma(fila, "ENVIA", "ENVIA2", "ENDERECO", *time),
        "ganho_sobre_sem_envio": round(
            soma(fila, "ENVIA", "ENVIA2", "ENDERECO", *time) - resumo["hoje"]["recuperavel_nossa_fila"], 2
        ),
        "tratativas_hoje": 5,
        "requer_aprovacao_time": 2,
        "dias_de_fila": 1.0,  # sem os 3 enviados, quem já esperava e o aviso que não compensa
        "minutos_por_tratativa": 4.8,
        "custo_reserva_atraso": 0.0,  # ninguém com mais de 10 dias de atraso
        "por_faixa": [
            {"codigo": codigo, "rotulo": rotulo, "quantidade": quantidade}
            for (codigo, rotulo, _), quantidade in zip(respostas.FAIXAS_DE_ATRASO, [1, 0, 1, 1, 0], strict=True)
        ],
    }


def test_impacto_e_resumo_contam_a_mesma_coisa(fila):
    resumo = buscar("/api/resumo")
    impacto = buscar("/api/impacto")
    envio = resumo["envio_automatico"]
    chegada, nossa = impacto["comparacao"]

    assert (chegada["ordem"], nossa["ordem"]) == ("chegada", "nossa")
    assert nossa["sem_envio"] == {"tratativas": 2, "recuperavel": resumo["hoje"]["recuperavel_nossa_fila"]}
    assert chegada["sem_envio"] == {"tratativas": 2, "recuperavel": resumo["hoje"]["recuperavel_ordem_chegada"]}
    assert nossa["com_envio"] == {"tratativas": envio["tratativas_hoje"], "recuperavel": envio["recuperavel_hoje"]}
    # Por chegada, o time pega os dois mais antigos que precisam de pessoa: o aviso de ENTREGUE não compensa
    # e PESSOA já esperava resposta.
    antigos = ("EXTRAVIO", "EXTRAVIO2")
    assert chegada["com_envio"] == {"tratativas": 5, "recuperavel": soma(fila, "ENVIA", "ENVIA2", "ENDERECO", *antigos)}
    assert envio["recuperavel_automatico"] == soma(fila, "ENVIA", "ENVIA2", "ENDERECO")

    curva = impacto["curva"]
    assert len(curva) == 4
    assert curva[0]["nossa_fila_com_envio"] == envio["recuperavel_hoje"]
    # No fim ficam de fora o aviso não enviado, que daria prejuízo, e quem já esperava resposta.
    assert soma(fila, "ENTREGUE") < 0
    assert curva[-1]["nossa_fila_com_envio"] == round(curva[-1]["nossa_fila"] - soma(fila, "ENTREGUE", "PESSOA"), 2)

    padrao = impacto["cenarios"][0]
    assert padrao["nossa_fila_com_envio"] == nossa["com_envio"]["recuperavel"]
    assert padrao["ordem_chegada_com_envio"] == chegada["com_envio"]["recuperavel"]


def test_cenarios_remedem_o_valor_dos_mesmos_enviados(fila):
    for cenario in modulo_fila.CENARIOS:
        medidas = modulo_fila.reavaliar(fila, cenario.premissas)
        assert [e.envio_automatico for e in medidas] == [e.envio_automatico for e in fila]


def test_premissas_do_envio():
    premissas = {p["codigo"]: p for p in buscar("/api/premissas")["premissas"]}

    assert premissas["envio_para_pessoa"]["fonte"] == "nossa"
    assert premissas["envio_tempo"]["valor"] == "Não gasta tempo do time"
    assert "30%" in premissas["envio_eficacia"]["valor"] and "50%" in premissas["envio_eficacia"]["valor"]
    assert "lembrar do pagamento" in premissas["envio_escopo"]["valor"]
    assert (premissas["tempo_tratativa"]["valor"], premissas["tempo_tratativa"]["fonte"]) == ("12 minutos", "desafio")


@pytest.mark.parametrize(
    ("tipo", "acao", "espera"),
    [
        ("endereco_divergente", "confirmar_endereco", "aguardando_cliente"),
        ("pagamento_pendente", "lembrar_pagamento", "aguardando_cliente"),
        ("ruptura_pos_venda", "avisar_cliente", "aguardando_cliente"),
        ("rastreio_parado", "cobrar_transportadora", "aguardando_transportadora"),
    ],
)
def test_vai_para_uma_pessoa_quem_ja_espera_o_destinatario(criar_pedido, tipo, acao, espera):
    for status in ("aberta", "em_analise", "aguardando_cliente", "aguardando_transportadora"):
        pedido = criar_pedido(tipo=tipo, status=status, dias_atraso=4, valor=300.0)
        [excecao] = modulo_fila.montar_fila([pedido])
        para_a_pessoa = status == espera

        assert excecao.decisao.acao == excecao.acao_envio == acao
        assert excecao.envio_automatico is not para_a_pessoa
        assert excecao.vai_para_pessoa is para_a_pessoa
