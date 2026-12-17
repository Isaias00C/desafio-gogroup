import json
from dataclasses import replace
from datetime import date

import pytest
from fastapi.testclient import TestClient

import envio_automatico
import fila as modulo_fila
import respostas
from agente import VERSAO
from consultas import Operacao, consultar_pedido
from dados import Cliente
from investigacoes import ARQUIVO, _assinatura
from main import app, obter_investigacoes, obter_operacao
from validacao import validar

client = TestClient(app)

MOTIVO = "Já está aguardando a transportadora; repetir a cobrança não resolve."
COBRAR = "cobrar_transportadora"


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
    assert {e.pedido.order_id: e.para_pessoa_motivo for e in fila if e.para_pessoa_motivo} == {"PESSOA": MOTIVO}


@pytest.mark.parametrize(
    "campos",
    [
        {"tipo": "atraso_entrega", "dias_atraso": 0},  # alarme falso
        {"tipo": "rastreio_parado", "dias_atraso": 0},  # nada a recuperar ainda
        {"tipo": "atraso_entrega", "dias_atraso": 3, "data_entrega": date(2026, 9, 20)},  # avisar custa mais
        {"tipo": "extravio"},  # precisa de aprovação
        # Cliente de alto valor: reenviar recupera mais do que cobrar.
        {"tipo": "atraso_entrega", "dias_atraso": 15, "cliente": Cliente(n_pedidos=1, receita_acumulada=2000.0)},
    ],
)
def test_quem_nao_e_candidato_nao_sai_nem_vai_para_a_pessoa(criar_pedido, campos):
    for status in ("aberta", "aguardando_transportadora", "aguardando_cliente"):
        [excecao] = modulo_fila.montar_fila([criar_pedido(status=status, **campos)])

        assert (excecao.envio_automatico, excecao.para_pessoa_motivo) == (False, None)


def test_lista_do_time_pula_os_enviados_sem_mudar_a_posicao(fila):
    ordenada = modulo_fila.na_fila(fila)
    assert [e.posicao for e in ordenada] == list(range(1, 8))

    esperados = [e.pedido.order_id for e in ordenada if not e.envio_automatico][:2]
    assert [e.pedido.order_id for e in fila if e.tratar_hoje] == esperados
    hoje = buscar("/api/excecoes", tratar_hoje=True)["itens"]
    assert [i["order_id"] for i in hoje] == esperados


def test_mensagem_de_atraso(criar_pedido):
    pedido = criar_pedido(
        order_id="T9", tipo="atraso_entrega", dias_atraso=1, cidade="Cidade Teste", uf="BA",
        prometida_correta=date(2026, 9, 8),
    )

    assert envio_automatico.mensagem(pedido, COBRAR) == {
        "destinatario": "transportadora",
        "assunto": "Pedido T9: localização e nova previsão de entrega",
        "texto": (
            "Olá, Transportadora Teste.\n\n"
            "O pedido T9, com destino a Cidade Teste/BA, está com 1 dia útil de atraso. "
            "A data prometida de entrega era 08/09/2026.\n\n"
            "Pedimos que informem a localização atual, o motivo da parada e a nova previsão de entrega.\n\n"
            "Equipe Marca Teste"
        ),
    }


def test_mensagem_sem_atraso_e_no_plural(criar_pedido):
    parado = criar_pedido(tipo="rastreio_parado", dias_atraso=0, prometida_correta=date(2026, 10, 1))
    atrasado = criar_pedido(tipo="rastreio_parado", dias_atraso=6)

    texto = envio_automatico.mensagem(parado, COBRAR)["texto"]
    assert "está com o rastreio parado, ainda dentro do prazo" in texto
    assert "01/10/2026" in texto
    assert "R$" not in texto and "http" not in texto and "atraso" not in texto
    assert "6 dias úteis de atraso" in envio_automatico.mensagem(atrasado, COBRAR)["texto"]


def test_lista_e_detalhe_trazem_o_envio(fila):
    itens = {i["order_id"]: i for i in buscar("/api/excecoes")["itens"]}

    assert itens["ENVIA"]["envio_automatico"] is True
    assert itens["ENVIA"]["tratar_hoje"] is False
    assert "sem ocupar o time" in itens["ENVIA"]["motivo"]
    assert (itens["PESSOA"]["envio_automatico"], itens["PESSOA"]["para_pessoa_motivo"]) == (False, MOTIVO)

    enviado = buscar("/api/excecoes/ENVIA")["envio"]
    assert enviado == envio_automatico.mensagem(por_id(fila)["ENVIA"].pedido, COBRAR)
    assert buscar("/api/excecoes/ENDERECO")["envio"]["destinatario"] == "cliente"
    assert buscar("/api/excecoes/PESSOA")["envio"] is None
    assert buscar("/api/excecoes/EXTRAVIO")["envio"] is None


def test_envios(fila):
    enviados = buscar("/api/envios")
    pessoas = buscar("/api/envios", situacao="pessoa")

    for corpo in (enviados, pessoas):
        assert (corpo["enviados"], corpo["para_pessoa"]) == (3, 1)
        assert corpo["recuperavel_enviados"] == soma(fila, "ENVIA", "ENVIA2", "ENDERECO")
    assert (enviados["total"], pessoas["total"]) == (3, 1)
    # Do maior atraso para o menor.
    assert [i["order_id"] for i in enviados["itens"]] == ["ENVIA", "ENVIA2", "ENDERECO"]
    assert all(i["situacao"] == "enviado" and i["motivo"] is None and i["texto"] for i in enviados["itens"])
    endereco = enviados["itens"][-1]
    assert (endereco["tipo"], endereco["tipo_rotulo"]) == ("endereco_divergente", "Endereço divergente")
    assert (endereco["acao"], endereco["acao_rotulo"]) == ("confirmar_endereco", "Confirmar o endereço")
    assert (endereco["destinatario"], endereco["faixa_atraso"]) == ("cliente", "sem_atraso")
    [pessoa] = pessoas["itens"]
    assert (pessoa["order_id"], pessoa["situacao"], pessoa["motivo"]) == ("PESSOA", "pessoa", MOTIVO)
    assert (pessoa["assunto"], pessoa["texto"], pessoa["destinatario"]) == (None, None, "transportadora")

    segunda = buscar("/api/envios", pagina=2, por_pagina=1)
    assert (segunda["total"], segunda["itens"]) == (3, enviados["itens"][1:2])


def test_envios_filtra_sem_mudar_as_contagens(fila):
    geral = buscar("/api/envios")
    assert [(f["codigo"], f["quantidade"]) for f in geral["por_faixa"]] == [
        ("sem_atraso", 1), ("de_1_a_2", 0), ("de_3_a_5", 1), ("de_6_a_10", 1), ("mais_de_10", 0),
    ]
    assert [(a["codigo"], a["quantidade"]) for a in geral["por_acao"]] == [
        ("cobrar_transportadora", 2), ("confirmar_endereco", 1), ("avisar_cliente", 0), ("lembrar_pagamento", 0),
    ]

    for filtros, esperados in (
        ({"faixa": "de_6_a_10"}, ["ENVIA"]),
        ({"acao": "confirmar_endereco"}, ["ENDERECO"]),
        ({"acao": "cobrar_transportadora", "faixa": "de_3_a_5"}, ["ENVIA2"]),
        ({"acao": "lembrar_pagamento"}, []),
    ):
        corpo = buscar("/api/envios", **filtros)
        assert ([i["order_id"] for i in corpo["itens"]], corpo["total"]) == (esperados, len(esperados))
        assert (corpo["por_faixa"], corpo["por_acao"]) == (geral["por_faixa"], geral["por_acao"])
        assert (corpo["enviados"], corpo["recuperavel_enviados"]) == (3, geral["recuperavel_enviados"])


@pytest.mark.parametrize(
    ("dias", "faixa"),
    [
        (0, "sem_atraso"), (1, "de_1_a_2"), (2, "de_1_a_2"), (3, "de_3_a_5"), (5, "de_3_a_5"),
        (6, "de_6_a_10"), (10, "de_6_a_10"), (11, "mais_de_10"),
    ],
)
def test_limites_das_faixas_de_atraso(dias, faixa):
    assert respostas.faixa_de_atraso(dias) == faixa


@pytest.mark.parametrize(
    "parametros",
    [{"situacao": "outra"}, {"por_pagina": 101}, {"pagina": 0}, {"faixa": "verde"}, {"acao": "reenviar"}],
)
def test_envios_recusa_parametro_invalido(fila, parametros):
    assert client.get("/api/envios", params=parametros).status_code == 422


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
        "recuperavel_automatico": soma(fila, "ENVIA", "ENVIA2", "ENDERECO"),
        "recuperavel_time": soma(fila, *time),
        "recuperavel_hoje": soma(fila, "ENVIA", "ENVIA2", "ENDERECO", *time),
        "ganho_sobre_sem_envio": round(
            soma(fila, "ENVIA", "ENVIA2", "ENDERECO", *time) - resumo["hoje"]["recuperavel_nossa_fila"], 2
        ),
        "tratativas_hoje": 5,
        "requer_aprovacao_time": 2,
        "dias_de_fila": 2.0,
        "minutos_por_tratativa": 4.8,
    }


def test_impacto_resumo_e_envios_contam_a_mesma_coisa(fila):
    resumo = buscar("/api/resumo")
    impacto = buscar("/api/impacto")
    envios = buscar("/api/envios")
    envio = resumo["envio_automatico"]
    chegada, nossa = impacto["comparacao"]

    assert (chegada["ordem"], nossa["ordem"]) == ("chegada", "nossa")
    assert nossa["sem_envio"] == {"tratativas": 2, "recuperavel": resumo["hoje"]["recuperavel_nossa_fila"]}
    assert chegada["sem_envio"] == {"tratativas": 2, "recuperavel": resumo["hoje"]["recuperavel_ordem_chegada"]}
    assert nossa["com_envio"] == {"tratativas": envio["tratativas_hoje"], "recuperavel": envio["recuperavel_hoje"]}
    # Por chegada, o time pega os dois mais antigos que não foram enviados.
    antigos = ("EXTRAVIO", "ENTREGUE")
    assert chegada["com_envio"] == {"tratativas": 5, "recuperavel": soma(fila, "ENVIA", "ENVIA2", "ENDERECO", *antigos)}
    assert envio["recuperavel_automatico"] == envios["recuperavel_enviados"]

    curva = impacto["curva"]
    assert len(curva) == 4
    assert curva[0]["nossa_fila_com_envio"] == envio["recuperavel_hoje"]
    assert curva[-1]["nossa_fila_com_envio"] == curva[-1]["nossa_fila"]

    padrao = impacto["cenarios"][0]
    assert padrao["nossa_fila_com_envio"] == nossa["com_envio"]["recuperavel"]
    assert padrao["ordem_chegada_com_envio"] == chegada["com_envio"]["recuperavel"]


def test_cenarios_remedem_o_valor_dos_mesmos_enviados(fila):
    for cenario in modulo_fila.CENARIOS:
        medidas = modulo_fila.reavaliar(fila, cenario.premissas)
        assert [e.envio_automatico for e in medidas] == [e.envio_automatico for e in fila]


def test_investigacao_da_ia_nao_desfaz_o_envio(criar_pedido, tmp_path):
    pedido = criar_pedido(order_id="T1", tipo="atraso_entrega", dias_atraso=11)
    montada = tuple(modulo_fila.montar_fila([pedido]))
    [excecao] = montada
    assert excecao.envio_automatico  # a regra cobra, mas reenviar também é uma opção
    guardada = {
        "versao": VERSAO, "assinatura": _assinatura(excecao), "modelo": "teste",
        "gerado_em": "2026-10-01T12:00:00Z", "decisao": "reenviar", "confianca": "alta",
        "diagnostico": "Teste", "evidencias": [], "justificativa": "Escolha do teste",
        "mensagem": {"destinatario": "cliente", "assunto": "Teste", "texto": "Teste"}, "passos": [],
    }
    conteudo = {"uso": {"dia": "", "quantidade": 0}, "investigacoes": {"T1": guardada}}
    (tmp_path / ARQUIVO).write_text(json.dumps(conteudo), encoding="utf-8")
    app.dependency_overrides[obter_operacao] = lambda: Operacao(montada, {})
    obter_investigacoes.cache_clear()
    try:
        corpo = buscar("/api/excecoes/T1")
        [item] = buscar("/api/excecoes")["itens"]
        envios = buscar("/api/envios")
    finally:
        app.dependency_overrides.clear()
        obter_investigacoes.cache_clear()

    for visto in (corpo, item):
        assert (visto["decisao"], visto["origem"], visto["envio_automatico"]) == ("reenviar", "ia", True)
        assert "o envio automático (cobrança à transportadora) já saiu" in visto["motivo"]
    assert corpo["envio"]["destinatario"] == "transportadora"
    assert envios["recuperavel_enviados"] == excecao.valor_recuperavel


def test_premissas_do_envio():
    premissas = {p["codigo"]: p for p in buscar("/api/premissas")["premissas"]}

    assert premissas["envio_para_pessoa"]["fonte"] == "nossa"
    assert premissas["envio_tempo"]["valor"] == "Não gasta tempo do time"
    assert "30%" in premissas["envio_eficacia"]["valor"] and "50%" in premissas["envio_eficacia"]["valor"]
    assert "lembrar do pagamento" in premissas["envio_escopo"]["valor"]
    assert (premissas["tempo_tratativa"]["valor"], premissas["tempo_tratativa"]["fonte"]) == ("12 minutos", "desafio")


SITUACOES = [
    ("cobrar_transportadora", {"tipo": "atraso_entrega", "dias_atraso": 1}),
    ("cobrar_transportadora", {"tipo": "atraso_entrega", "dias_atraso": 12}),
    ("cobrar_transportadora", {"tipo": "rastreio_parado", "prometida_correta": date(2026, 10, 2)}),
    ("confirmar_endereco", {"tipo": "endereco_divergente"}),
    ("lembrar_pagamento", {"tipo": "pagamento_pendente"}),
    ("avisar_cliente", {"tipo": "atraso_entrega", "dias_atraso": 4, "data_entrega": date(2026, 9, 14)}),
    ("avisar_cliente", {"tipo": "ruptura_pos_venda"}),
]


@pytest.mark.parametrize(("acao", "campos"), SITUACOES)
def test_texto_passa_nas_conferencias_das_mensagens_da_ia(criar_pedido, acao, campos):
    [excecao] = modulo_fila.montar_fila([criar_pedido(order_id="GC0000001", **campos)])
    pedido = excecao.pedido
    mensagem = envio_automatico.mensagem(pedido, acao)
    consultado = consultar_pedido(excecao, Operacao((excecao,), {})).dados
    decisao = {
        "decisao": acao, "confianca": "alta", "diagnostico": "Teste.", "justificativa": "Teste.",
        "evidencias": ["Teste."], "mensagem": mensagem,
    }

    assert validar(decisao, pedido, excecao.opcoes, json.dumps(consultado, ensure_ascii=False)) == []
    assert pedido.order_id in mensagem["texto"]
    assert mensagem["texto"].startswith("Olá") and mensagem["texto"].endswith("Equipe Marca Teste")
    assert "R$" not in mensagem["texto"]
    if acao != "cobrar_transportadora":
        assert mensagem["texto"].startswith("Olá!") and mensagem["destinatario"] == "cliente"
        assert pedido.transportadora not in mensagem["texto"]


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
        assert bool(excecao.para_pessoa_motivo) is para_a_pessoa
