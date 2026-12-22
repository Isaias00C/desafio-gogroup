"""A análise gravada nas rotas: só a que vale, com a conferência de agora, e a fila que sai dela."""

import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from agente import analise
from main import app, obter_analises, obter_investigacoes, obter_operacao
from repositories.analises_json import ArquivoDeAnalises
from scripts.analisar_pedidos import escolher
from services.analises import Analises, montar_contexto
from services.analises_na_tela import AnalisesNaTela
from services.decisao import ROTULOS
from services.fila import dependem_de_pessoa, montar_fila
from services.operacao import Operacao
from services.pedidos import Rota
from services.regras import carregar_regras

client = TestClient(app)


@pytest.fixture
def fila(criar_pedido):
    pedidos = [
        criar_pedido(order_id="T1", customer_id="SEGREDO1", valor=80.0),
        criar_pedido(order_id="T2", customer_id="SEGREDO2", valor=900.0),
        criar_pedido(order_id="T3", customer_id="SEGREDO3", tipo="endereco_divergente", valor=300.0),
    ]
    montada = tuple(montar_fila(pedidos))
    app.dependency_overrides[obter_operacao] = lambda: Operacao(montada, {("Transportadora Teste", "SP"): Rota(3, 10.0)})
    for cache in (obter_analises, obter_investigacoes):
        cache.cache_clear()
    yield montada
    app.dependency_overrides.clear()
    obter_analises.cache_clear()


def buscar(caminho, **parametros):
    resposta = client.get(caminho, params=parametros)
    assert resposta.status_code == 200
    return resposta.json()


def por_id(fila):
    return {e.pedido.order_id: e for e in fila}


def gravar(fila, order_id, **campos):
    """Grava como o script: uma resposta aceita do modelo para o pedido."""
    excecao = por_id(fila)[order_id]
    destinatario = {"reenviar": "cd", "confirmar_endereco": "cliente"}[excecao.decisao.acao]
    texto = {
        "cd": f"Enviar de novo o produto do pedido {order_id} e confirmar quando sair.\n\nEquipe de Operações",
        "cliente": f"Olá. O endereço do pedido {order_id} não confere. Envie o endereço completo.\n\nEquipe Marca Teste",
    }[destinatario]
    decisao = {
        "alarme_falso": False,
        "diagnostico": "O pedido tem um problema registrado.",
        "acao": excecao.decisao.acao,
        "justificativa": "É a ação indicada para o caso.",
        "confianca": "alta",
        "passar_para_pessoa": False,
        "motivo_para_pessoa": "",
        "mensagem": {"destinatario": destinatario, "assunto": f"Pedido {order_id}", "texto": texto},
        **campos,
    }
    chamada = {"id": "c1", "type": "function", "function": {
        "name": "registrar_decisao", "arguments": json.dumps(decisao, ensure_ascii=False),
    }}
    resposta = {"choices": [{"message": {"tool_calls": [chamada]}}], "usage": {}}
    analises = Analises()
    contexto = montar_contexto(fila, carregar_regras())
    guardada = analises.analisar(excecao, contexto, lambda *_: resposta)
    assert not guardada["reprovada"], guardada["recusas"]


def adulterar(order_id, **campos):
    """Como uma resposta aceita antes de a conferência ficar mais exigente."""
    arquivo = ArquivoDeAnalises(analise.VERSAO)
    arquivo.guardar(order_id, {**arquivo.ler()[order_id], **campos})


def test_sem_arquivo_tudo_vazio(fila):
    pendencias = buscar("/api/pendencias")
    assert pendencias["analisados_ia"] == 0 and all(i["analise_ia"] is None for i in pendencias["itens"])
    assert buscar(f"/api/pendencias/{pendencias['itens'][0]['order_id']}")["analise_ia"] is None
    assert buscar("/api/liberados")["analisados_ia"] == 0
    assert buscar("/api/acompanhamento/casos")["analisados_ia"] == 0
    assert buscar("/api/analises") == {
        "total": 0, "pagina": 1, "por_pagina": 50,
        "contagem": {"analisados": 0, "passou": 0, "precisa_de_voce": 0, "pela_politica": 0}, "travas": [], "itens": [],
        "anterior_em": None, "ultima_rodada": None,
    }


def test_sem_analise_tudo_fica_aguardando_e_nada_sai_pela_regra(fila):
    pendencias = buscar("/api/pendencias")
    resumo = buscar("/api/resumo")

    assert sorted(i["order_id"] for i in pendencias["itens"]) == ["T1", "T2", "T3"]
    assert {i["regra"] for i in pendencias["itens"]} == {"aguardando_ia"}
    assert (resumo["envio_automatico"]["enviados"], resumo["automacao"]["liberados"]) == (0, 0)
    assert buscar("/api/acompanhamento")["total_casos"] == 0
    assert buscar("/api/analises/andamento") == {"pedidos": []}


def test_a_analise_manda_na_fila_e_nos_totais(fila):
    gravar(fila, "T2")
    gravar(fila, "T3")

    pendencias = buscar("/api/pendencias")

    assert sorted(i["order_id"] for i in pendencias["itens"]) == ["T1", "T2"]  # T3 a IA fez
    assert pendencias["analisados_ia"] == 1
    assert buscar("/api/resumo")["envio_automatico"]["enviados"] == 1
    assert buscar("/api/decisoes")["origem"] == {"regra": 1, "ia": 2}
    barrado = next(i for i in pendencias["itens"] if i["order_id"] == "T2")
    assert barrado["regra"] == "risco_alto" and "valor em risco passa do limite" in barrado["motivo"]
    sugestao = buscar("/api/pendencias/T2")["sugestao"]
    assert (sugestao["origem"], sugestao["mensagem"]["destinatario"]) == ("ia", "cd")
    assert [r["codigo"] for r in buscar("/api/resumo")["automacao"]["por_regra"]].count("risco_alto") == 1
    item = next(i for i in buscar("/api/pendencias")["itens"] if i["order_id"] == "T2")["analise_ia"]
    assert set(item) == {"situacao", "origem", "confianca", "feito_em", "concorda_com_regra", "travas"}
    assert item["concorda_com_regra"] is True
    assert (item["situacao"], item["confianca"]) == ("precisa_de_voce", "alta")
    assert {"risco_alto", "acima_do_limite"} <= {t["codigo"] for t in item["travas"]}
    assert set(item["travas"][0]) == {"codigo", "rotulo"}

    detalhe = buscar("/api/pendencias/T2")["analise_ia"]
    assert set(detalhe) == {
        "situacao", "acao", "acao_rotulo", "concorda_com_regra", "diagnostico", "justificativa", "confianca",
        "travas", "mensagem", "provedor", "modelo", "feito_em", "envio", "acao_regra_rotulo", "complexidade",
        "complexidade_motivo", "motivo_para_pessoa", "consultas", "origem", "cuidados",
    }
    assert detalhe["acao_regra_rotulo"] == ROTULOS[por_id(fila)["T2"].decisao.acao]
    assert detalhe["concorda_com_regra"] and detalhe["mensagem"]["destinatario"] == "cd"
    assert set(detalhe["travas"][0]) == {"codigo", "rotulo", "valor", "limite"}


def test_as_analises_vem_da_mais_recente_para_a_mais_antiga_entre_as_paginas(fila):
    for order_id, hora in (("T1", "08"), ("T2", "10"), ("T3", "09")):
        gravar(fila, order_id)
        adulterar(order_id, feito_em=f"2026-12-21T{hora}:00:00Z")

    paginas = [buscar("/api/analises", por_pagina=1, pagina=n) for n in (1, 2, 3)]

    assert [p["itens"][0]["order_id"] for p in paginas] == ["T2", "T3", "T1"]
    assert [p["anterior_em"] for p in paginas] == [None, "2026-12-21T10:00:00Z", "2026-12-21T09:00:00Z"]


def test_a_rota_das_analises_filtra_os_itens_e_conta_o_conjunto_inteiro(fila):
    gravar(fila, "T2")
    gravar(fila, "T3")

    tudo = buscar("/api/analises")
    passou = buscar("/api/analises", situacao="passou")
    por_trava = buscar("/api/analises", trava="acima_do_limite", por_pagina=1)

    assert tudo["contagem"] == {"analisados": 2, "passou": 1, "precisa_de_voce": 1, "pela_politica": 0}
    assert (passou["total"], passou["contagem"]) == (1, tudo["contagem"])
    assert [(i["order_id"], i["como"]) for i in passou["itens"]] == [("T3", "mensagem")]
    assert por_trava["total"] == 1 and por_trava["travas"] == tudo["travas"]
    assert {t["codigo"]: t["casos"] for t in tudo["travas"]}["risco_alto"] == 1
    [item] = por_trava["itens"]
    assert set(item) == {
        "order_id", "acao", "acao_rotulo", "situacao", "como", "confianca", "feito_em", "travas", "justificativa",
        "mensagem", "envio", "origem", "cuidados",
    }
    assert item["order_id"] == "T2" and "SEGREDO" not in json.dumps(tudo)


def test_o_que_passa_nas_travas_vem_com_o_jeito_de_sair(fila):
    gravar(fila, "T1")

    [item] = buscar("/api/analises", situacao="passou")["itens"]

    assert (item["order_id"], item["como"], item["travas"]) == ("T1", "mensagem", [])


def test_as_listas_nao_levam_valor_em_reais_nem_dado_do_cliente(fila):
    gravar(fila, "T2", justificativa="Reenviar resolve. O pedido custou R$ 900,00. O cliente não é de alto valor.")

    [item] = buscar("/api/analises")["itens"]

    assert item["justificativa"] == "Reenviar resolve."
    assert "R$ 900,00" in buscar("/api/pendencias/T2")["analise_ia"]["justificativa"]

    adulterar("T2", mensagem={"destinatario": "cd", "assunto": "Pedido T2", "texto": "Enviar o pedido T2, de R$ 900,00."})
    obter_analises.cache_clear()
    [item] = buscar("/api/analises")["itens"]
    assert item["mensagem"] is None


def test_texto_que_nao_passa_mais_na_conferencia_nao_sai(fila):
    gravar(fila, "T1")
    mensagem = {"destinatario": "cd", "assunto": "Pedido T1", "texto": "O pedido T1 está parado desde 10/09/2026."}
    adulterar("T1", mensagem=mensagem)

    [item] = buscar("/api/analises")["itens"]
    detalhe = buscar("/api/pendencias")

    assert (item["situacao"], item["como"], item["mensagem"]) == ("precisa_de_voce", None, None)
    assert item["justificativa"] == "É a ação indicada para o caso."
    assert [t["codigo"] for t in item["travas"]] == ["texto_reprovado"]
    assert "parado desde" not in json.dumps([item, detalhe], ensure_ascii=False)

    adulterar("T1", justificativa="O pedido está parado há 25 dias.")
    obter_analises.cache_clear()
    [item] = buscar("/api/analises")["itens"]
    assert item["justificativa"] is None


def test_analise_de_fatos_antigos_nao_e_servida(fila):
    gravar(fila, "T1")
    mudou = tuple(replace(e, pedido=replace(e.pedido, status="em_analise")) for e in fila)
    app.dependency_overrides[obter_operacao] = lambda: Operacao(mudou, {})

    assert buscar("/api/analises")["contagem"]["analisados"] == 0


def test_hoje_pega_a_lista_do_dia_na_ordem_ate_o_maximo_pulando_o_feito(fila):
    analises, contexto = Analises(), montar_contexto(fila, carregar_regras())
    hoje = [e.pedido.order_id for e in dependem_de_pessoa(AnalisesNaTela().aplicar(fila, carregar_regras()))]
    primeiro = [e.pedido.order_id for e in escolher(fila, 1, contexto, analises, hoje=True)]
    assert primeiro == hoje[:1]

    gravar(fila, hoje[0])

    assert [e.pedido.order_id for e in escolher(fila, 10, contexto, analises, hoje=True)] == hoje[1:]
