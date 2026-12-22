"""A análise pedida na tela: conta os passos, passa pelas travas, não grava e respeita os limites do dia."""

import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from agente.provedores import FalhaDoModelo, LimiteAtingido
from main import app, fila_da_ia, fila_da_regra, obter_investigacoes, obter_operacao, obter_vagas
from repositories import armazenamento
from repositories.vagas_ao_vivo import DO_DIA, DO_VISITANTE, SEM_CONTAGEM, Vagas
from services import ao_vivo
from services.analises import montar_contexto
from services.fila import montar_fila
from services.operacao import Operacao
from services.regras import Regras
from vercel.blob import BlobServiceNotAvailable

REGRAS = Regras(limite_por_acao=60.0, teto_por_dia=100.0, limite_reembolso=30.0, limite_valor_em_risco=150.0)


def chamada(nome, **argumentos):
    funcao = {"name": nome, "arguments": json.dumps(argumentos, ensure_ascii=False)}
    return {
        "choices": [{"message": {"tool_calls": [{"id": "c1", "type": "function", "function": funcao}]}}],
        "usage": {"prompt_tokens": 1000, "completion_tokens": 100},
        "provedor": "anthropic", "modelo": "claude-haiku-5-5",
    }


def decisao(**campos):
    return chamada("registrar_decisao", **{
        "alarme_falso": False, "diagnostico": "O pedido foi extraviado.", "acao": "reenviar",
        "justificativa": "Reenviar resolve o problema.", "confianca": "alta",
        "precisa_contato_externo": True, "fatos_contraditorios": False, "exige_julgamento": False,
        "complexidade": "media", "motivo_da_complexidade": "basta reenviar",
        "passar_para_pessoa": False, "motivo_para_pessoa": "",
        "mensagem": {"destinatario": "cd", "assunto": "Pedido T1", "texto": (
            "Enviar de novo o produto do pedido T1 e confirmar quando sair.\n\nEquipe de Operações")},
        **campos,
    })


CONSULTA = chamada("consultar_dados", consultas=["investigar_causa"])


def modelo(*respostas):
    fila = iter(respostas)

    def conversar(*_):
        resposta = next(fila)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta

    return conversar


@pytest.fixture
def caso(criar_pedido):
    fila = tuple(montar_fila([criar_pedido(valor=80.0)]))
    return fila[0], montar_contexto(fila, REGRAS, rotas={})


def narrar(caso, *respostas, acao="reenviar", gasto=0.0):
    return [json.loads(linha) for linha in ao_vivo.narrar(caso[0], acao, caso[1], gasto, modelo(*respostas))]


def test_conta_a_consulta_a_correcao_e_a_decisao_sem_gravar(caso, tmp_path):
    eventos = narrar(caso, CONSULTA, decisao(confianca="certeza"), decisao())

    passos = [e["texto"] for e in eventos if e["evento"] == "passo"]
    assert passos[1:] == [
        "Investigou a causa provável", "Escolheu a ação e escreveu a mensagem",
        "O código recusou a resposta. A IA está corrigindo", "Escolheu a ação e escreveu a mensagem",
        "O código conferiu a resposta e aplicou as travas",
    ]
    final = eventos[-1]
    assert (final["evento"], final["mesma_acao"], final["tokens"]) == ("resultado", True, 3300)
    assert (final["analise"]["acao"], final["analise"]["situacao"]) == ("reenviar", "passou")
    assert not list(tmp_path.iterdir())


def test_as_travas_valem_e_a_outra_acao_e_avisada(caso):
    final = narrar(caso, CONSULTA, decisao(), acao="reembolsar", gasto=99.0)[-1]

    assert final["mesma_acao"] is False and final["analise"]["situacao"] == "precisa_de_voce"
    assert [t["codigo"] for t in final["analise"]["travas"]] == ["teto_do_dia"]


def test_duas_respostas_recusadas_vao_para_uma_pessoa(caso):
    ruim = decisao(confianca="certeza")
    final = narrar(caso, CONSULTA, ruim, ruim)[-1]

    assert final["mesma_acao"] is None and final["analise"]["acao"] is None
    assert "resposta_reprovada" in [t["codigo"] for t in final["analise"]["travas"]]


@pytest.mark.parametrize("erro, texto", [
    (LimiteAtingido(30), ao_vivo.OCUPADO), (FalhaDoModelo(), ao_vivo.FALHOU), (RuntimeError("SEGREDO"), ao_vivo.FALHOU),
])
def test_o_erro_chega_a_tela_sem_detalhe(caso, erro, texto):
    assert narrar(caso, erro)[-1] == {"evento": "erro", "texto": texto}


def test_o_tempo_acaba(caso, monkeypatch):
    monkeypatch.setattr(ao_vivo, "TEMPO_TOTAL", 0.0)
    assert narrar(caso, decisao())[-1]["texto"] == ao_vivo.FALHOU


def test_limites_por_visitante_e_por_dia():
    vagas = Vagas(por_dia=3, por_visitante=2)

    assert [vagas.reservar(v) for v in "aaabb"] == [None, None, DO_VISITANTE, None, DO_DIA]


class BlobFalso:
    def __init__(self, ja_marcadas=0, fora_do_ar=False):
        self.nomes = [f"ao_vivo/x{i}" for i in range(ja_marcadas)]
        self.fora_do_ar, self.operacoes = fora_do_ar, 0

    def put_blob(self, nome, conteudo, **_):
        self.operacoes += 1
        if self.fora_do_ar:
            raise BlobServiceNotAvailable()
        assert conteudo == b"{}" and "visitante" not in nome
        self.nomes.append(nome)

    def query_blobs(self, prefix):
        self.operacoes += 1
        return iter([SimpleNamespace(pathname=n) for n in self.nomes])


def test_no_site_a_conta_soma_todos_os_servidores_e_para_de_gastar_operacoes(monkeypatch):
    falso = BlobFalso(ja_marcadas=2)
    monkeypatch.setattr(armazenamento, "blob", falso)
    monkeypatch.setenv("BLOB_STORE_ID", "teste")
    vagas = Vagas(por_dia=3, por_visitante=9)

    assert [vagas.reservar("visitante") for _ in range(3)] == [None, DO_DIA, DO_DIA]
    assert falso.operacoes == 4  # a terceira nem foi ao Blob


def test_sem_conseguir_contar_nao_gasta(monkeypatch):
    monkeypatch.setattr(armazenamento, "blob", BlobFalso(fora_do_ar=True))
    monkeypatch.setenv("BLOB_STORE_ID", "teste")
    assert Vagas(3, 3).reservar("a") == SEM_CONTAGEM


@pytest.fixture
def site(criar_pedido, monkeypatch, sem_liberacao):
    fila = tuple(montar_fila([criar_pedido(valor=80.0)]))
    vagas = Vagas(por_dia=9, por_visitante=1)
    app.dependency_overrides[obter_operacao] = lambda: Operacao(fila, {})
    app.dependency_overrides[fila_da_ia] = fila_da_regra
    app.dependency_overrides[obter_vagas] = lambda: vagas
    monkeypatch.setenv("ANTHROPIC_API_KEY", "chave-de-teste")
    monkeypatch.setattr(ao_vivo, "Roteador", lambda *_, **__: modelo(CONSULTA, decisao()))
    obter_investigacoes.cache_clear()
    yield TestClient(app)
    app.dependency_overrides.clear()
    obter_investigacoes.cache_clear()


def test_a_rota_so_atende_a_lista_de_hoje_com_chave_e_dentro_do_limite(site, monkeypatch):
    rota = "/api/pendencias/T1/analise"
    assert site.post("/api/pendencias/OUTRO/analise").status_code == 404
    assert site.get("/api/pendencias/T1").json()["pode_analisar"] is True

    resposta = site.post(rota)
    assert resposta.status_code == 200
    assert json.loads(resposta.text.splitlines()[-1])["evento"] == "resultado"
    assert "C1" not in resposta.text  # o código do cliente não sai
    assert site.post(rota).status_code == 429

    monkeypatch.delenv("ANTHROPIC_API_KEY")  # a do Groq continua lá, e não basta
    assert site.post(rota).status_code == 503
    assert site.get("/api/pendencias/T1").json()["pode_analisar"] is False


