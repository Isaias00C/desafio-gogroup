import io
import json
import os
import threading
import urllib.error
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from vercel.blob import BlobNotFoundError, BlobServiceNotAvailable

import agente
import armazenamento
import cliente_groq
import investigacoes
from ambiente import carregar_env
from cliente_groq import ChamadaInvalida, FalhaDoGroq, LimiteAtingido
from consultas import CONSULTAS, Operacao
from dados import Rota
from fila import montar_fila
from investigacoes import ARQUIVO, Investigacoes
from main import app, obter_investigacoes, obter_operacao

client = TestClient(app)
ROTA = "/api/excecoes/GC0000001/investigar"


def chamada(nome, **argumentos):
    return responder_com(nome, json.dumps(argumentos))


def responder_com(nome, argumentos):
    funcao = {"name": nome, "arguments": argumentos}
    mensagem = {"role": "assistant", "tool_calls": [{"id": "1", "type": "function", "function": funcao}]}
    return {"choices": [{"message": mensagem}], "usage": {"total_tokens": 10}}


def decisao(**campos):
    return chamada("registrar_decisao", **{
        "decisao": "reembolsar",
        "confianca": "media",
        "diagnostico": "Pedido extraviado.",
        "evidencias": ["Aberto em 10/09/2026."],
        "justificativa": "O cliente já esperou demais.",
        "mensagem": {
            "destinatario": "cliente",
            "assunto": "Pedido GC0000001",
            "texto": "Olá, a solução do seu pedido está em análise.",
        },
        **campos,
    })


CONSULTA = chamada("consultar_dados", consultas=["consultar_pedido", "consultar_cliente", "avaliar_opcoes"])


class GroqSimulado:
    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.recebidas = []

    def __call__(self, mensagens, ferramentas, escolha, tempo_limite):
        self.recebidas.append((json.loads(json.dumps(mensagens)), escolha))
        resposta = self.respostas.pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta


@pytest.fixture
def operacao(criar_pedido):
    pedidos = [
        criar_pedido(order_id="GC0000001", customer_id="SEGREDO1"),
        criar_pedido(order_id="GC0000002", customer_id="SEGREDO1", tipo="pagamento_pendente"),
    ]
    rotas = {("Transportadora Teste", "SP"): Rota(3, 10.0), ("Outra", "SP"): Rota(4, 12.0)}
    dados = Operacao(tuple(montar_fila(pedidos)), rotas)
    guardadas = Investigacoes()
    app.dependency_overrides[obter_operacao] = lambda: dados
    app.dependency_overrides[obter_investigacoes] = lambda: guardadas
    yield dados
    app.dependency_overrides.clear()


@pytest.fixture
def groq(monkeypatch):
    def preparar(*respostas):
        simulado = GroqSimulado(*respostas)
        monkeypatch.setattr(cliente_groq, "conversar", simulado)
        return simulado

    return preparar


def test_investiga_discorda_da_regra_e_usa_o_valor_do_calculo(operacao, groq):
    simulado = groq(CONSULTA, decisao(custo=1, valor_recuperavel=9999))

    corpo = client.post(ROTA).json()

    assert (corpo["decisao"], corpo["decisao_regra"]) == ("reembolsar", "reenviar")
    assert corpo["concorda_com_regra"] is False
    assert (corpo["custo"], corpo["valor_recuperavel"]) == (100.0, -37.09)
    assert (corpo["origem"], corpo["do_cache"], corpo["requer_aprovacao"]) == ("ia", False, True)
    assert [p["ferramenta"] for p in corpo["passos"]] == [
        "consultar_pedido", "consultar_cliente", "avaliar_opcoes", "registrar_decisao",
    ]
    assert len(simulado.recebidas) == 2


def test_nao_envia_customer_id_nem_a_decisao_da_regra(operacao, groq):
    simulado = groq(chamada("consultar_dados", consultas=list(CONSULTAS)), decisao())

    assert client.post(ROTA).status_code == 200
    enviado = json.dumps(simulado.recebidas, ensure_ascii=False)
    assert "SEGREDO" not in enviado
    assert "customer_id" not in enviado
    assert "decisao_regra" not in enviado
    assert "chave-de-teste" not in enviado


def test_aparece_na_lista_e_nas_decisoes_mas_nao_no_resumo(operacao, groq):
    groq(CONSULTA, decisao())
    resumo, impacto = client.get("/api/resumo").json(), client.get("/api/impacto").json()
    client.post(ROTA)

    item = client.get("/api/excecoes", params={"decisao": "reembolsar"}).json()["itens"][0]
    assert (item["order_id"], item["origem"], item["posicao"]) == ("GC0000001", "ia", 1)
    assert (item["custo_acao"], item["valor_recuperavel"]) == (100.0, -37.09)
    assert client.get("/api/decisoes").json()["origem"] == {"regra": 1, "ia": 1}
    detalhe = client.get("/api/excecoes/GC0000001").json()
    assert detalhe["origem"] == "ia"
    assert detalhe["investigacao"]["do_cache"] is True
    assert detalhe["investigacao"]["concorda_com_regra"] is False
    assert client.get("/api/resumo").json() == resumo
    assert client.get("/api/impacto").json() == impacto


def test_segunda_vez_vem_do_cache_mesmo_depois_de_reiniciar(operacao, groq, tmp_path):
    simulado = groq(CONSULTA, decisao())
    primeira = client.post(ROTA).json()
    reiniciado = Investigacoes()
    app.dependency_overrides[obter_investigacoes] = lambda: reiniciado

    segunda = client.post(ROTA).json()

    assert segunda == {**primeira, "do_cache": True}
    assert len(simulado.recebidas) == 2
    gravado = (tmp_path / ARQUIVO).read_text(encoding="utf-8")
    assert "SEGREDO" not in gravado
    assert "chave-de-teste" not in gravado


def test_mudanca_na_conta_descarta_o_que_foi_guardado(operacao, groq, criar_pedido):
    groq(CONSULTA, decisao())
    client.post(ROTA)
    mudou = Operacao(tuple(montar_fila([criar_pedido(order_id="GC0000001", valor=120.0)])), operacao.rotas)
    app.dependency_overrides[obter_operacao] = lambda: mudou

    detalhe = client.get("/api/excecoes/GC0000001").json()

    assert (detalhe["origem"], detalhe["investigacao"]) == ("regra", None)


def test_versao_antiga_do_agente_descarta_o_que_foi_guardado(operacao, groq, tmp_path):
    groq(CONSULTA, decisao())
    client.post(ROTA)
    arquivo = tmp_path / ARQUIVO
    antigo = json.loads(arquivo.read_text(encoding="utf-8"))
    del antigo["investigacoes"]["GC0000001"]["versao"]
    arquivo.write_text(json.dumps(antigo), encoding="utf-8")
    reiniciado = Investigacoes()
    app.dependency_overrides[obter_investigacoes] = lambda: reiniciado

    assert client.get("/api/excecoes/GC0000001").json()["investigacao"] is None


def test_contradicao_com_os_fatos_pede_nova_tentativa(operacao, groq):
    simulado = groq(CONSULTA, decisao(diagnostico="O pedido já foi entregue."), decisao())

    assert client.post(ROTA).status_code == 200
    assert "NÃO FOI ENTREGUE" in simulado.recebidas[0][0][1]["content"]
    assert "contradiz os dados" in simulado.recebidas[-1][0][-1]["content"]


def test_sem_permissao_para_gravar_fica_em_memoria(operacao, groq, monkeypatch, tmp_path):
    monkeypatch.setenv("INVESTIGACOES_DIR", str(tmp_path / "nao_existe"))
    groq(CONSULTA, decisao())

    assert client.post(ROTA).status_code == 200
    assert client.post(ROTA).json()["do_cache"] is True


@pytest.mark.parametrize(
    "ruim",
    [
        decisao(decisao="lembrar_pagamento"),
        decisao(justificativa=""),
        decisao(justificativa="Evita R$ 77,77."),
        responder_com("registrar_decisao", "{quebrado"),
        ChamadaInvalida(),
        {"choices": [{"message": {"content": "Eu reenviaria."}}]},
    ],
)
def test_resposta_ruim_tem_uma_segunda_chance_e_depois_vira_502(operacao, groq, ruim, monkeypatch):
    monkeypatch.setenv("IA_INTERVALO_SEGUNDOS", "0")
    groq(CONSULTA, ruim, ruim)
    resposta = client.post(ROTA)
    assert resposta.status_code == 502
    assert "decisão válida" in resposta.json()["detail"]
    assert client.get("/api/excecoes/GC0000001").json()["investigacao"] is None

    groq(CONSULTA, ruim, decisao())
    assert client.post(ROTA).status_code == 200


def test_o_motivo_da_recusa_volta_para_o_modelo(operacao, groq):
    simulado = groq(CONSULTA, decisao(decisao="lembrar_pagamento"), decisao())
    client.post(ROTA)

    ultima = simulado.recebidas[-1][0][-1]
    assert ultima["role"] == "tool"
    assert "reembolsar" in ultima["content"]


def test_nao_decide_sem_consultar(operacao, groq):
    groq(decisao(), CONSULTA, decisao())
    assert client.post(ROTA).status_code == 200


def test_para_no_limite_de_passos(operacao, groq):
    simulado = groq(*[CONSULTA] * 20)

    assert client.post(ROTA).status_code == 502
    assert len(simulado.recebidas) == agente.MAXIMO_DE_CHAMADAS
    assert simulado.recebidas[-1][1] == agente.SO_REGISTRAR


def test_falha_do_groq_vira_502_e_sem_chave_vira_503(operacao, groq, monkeypatch):
    groq(FalhaDoGroq())
    assert client.post(ROTA).status_code == 502

    monkeypatch.delenv("GROQ_API_KEY")
    resposta = client.post(ROTA)
    assert resposta.status_code == 503
    assert "GROQ_API_KEY" in resposta.json()["detail"]


def test_pedido_inexistente(operacao, groq):
    groq()
    assert client.post("/api/excecoes/NADA/investigar").status_code == 404


def test_espera_curta_do_groq_e_respeitada(operacao, groq, monkeypatch):
    esperas = []
    monkeypatch.setattr(agente.time, "sleep", esperas.append)
    groq(CONSULTA, LimiteAtingido(5), decisao())

    assert client.post(ROTA).status_code == 200
    assert esperas == [5]


def test_espera_longa_do_groq_vira_429_e_bloqueia_novas_chamadas(operacao, groq, monkeypatch):
    monkeypatch.setenv("IA_INTERVALO_SEGUNDOS", "0")
    simulado = groq(LimiteAtingido(300))

    resposta = client.post(ROTA)
    assert (resposta.status_code, resposta.headers["retry-after"]) == (429, "300")
    assert client.post("/api/excecoes/GC0000002/investigar").status_code == 429
    assert len(simulado.recebidas) == 1


def test_intervalo_por_ip_e_teto_diario(operacao, groq, monkeypatch):
    groq(CONSULTA, decisao())
    client.post(ROTA)
    outro = "/api/excecoes/GC0000002/investigar"

    resposta = client.post(outro)
    assert resposta.status_code == 429
    assert 0 < int(resposta.headers["retry-after"]) <= investigacoes.INTERVALO_SEGUNDOS + 1

    monkeypatch.setenv("IA_INTERVALO_SEGUNDOS", "0")
    monkeypatch.setenv("IA_LIMITE_DIARIO", "1")
    assert "limite de investigações de hoje" in client.post(outro).json()["detail"]
    assert client.post(ROTA).json()["do_cache"] is True  # o cache não gasta o limite


def test_investigacoes_simultaneas_do_mesmo_pedido_fazem_uma_so(operacao, monkeypatch):
    simulado = GroqSimulado(CONSULTA, decisao())
    comecou, liberar = threading.Event(), threading.Event()

    def lento(*args):
        comecou.set()
        assert liberar.wait(5)
        return simulado(*args)

    monkeypatch.setattr(cliente_groq, "conversar", lento)
    guardadas = Investigacoes()
    excecao = operacao.excecoes[0]
    respostas = []

    def investigar(ip):
        respostas.append(guardadas.investigar(excecao, operacao, ip))

    primeira = threading.Thread(target=investigar, args=("a",))
    primeira.start()
    assert comecou.wait(5)
    segunda = threading.Thread(target=investigar, args=("b",))
    segunda.start()
    segunda.join(0.2)
    assert segunda.is_alive()
    liberar.set()
    primeira.join(5)
    segunda.join(5)

    assert sorted(r["do_cache"] for r in respostas) == [False, True]
    assert len(simulado.recebidas) == 2


@pytest.mark.parametrize(
    ("status", "corpo", "esperado"),
    [
        (429, {"error": {"code": "rate_limit_exceeded"}}, LimiteAtingido),
        (400, {"error": {"code": "tool_use_failed"}}, ChamadaInvalida),
        (401, {"error": {"code": "invalid_api_key", "message": "chave-de-teste"}}, FalhaDoGroq),
        (500, {}, FalhaDoGroq),
    ],
)
def test_erros_do_groq_sem_expor_a_chave(monkeypatch, caplog, status, corpo, esperado):
    def falhar(pedido, timeout):
        conteudo = io.BytesIO(json.dumps(corpo).encode())
        raise urllib.error.HTTPError(pedido.full_url, status, "erro", {"retry-after": "7.2"}, conteudo)

    monkeypatch.setattr("urllib.request.urlopen", falhar)
    with pytest.raises(esperado) as erro:
        cliente_groq.conversar([], [], "required", 5)

    assert "chave-de-teste" not in caplog.text + str(erro.value)
    if status == 429:
        assert erro.value.esperar_segundos == 8


def test_env_nao_sobrescreve_o_ambiente(monkeypatch, tmp_path):
    arquivo = tmp_path / ".env"
    arquivo.write_text('# comentário\nGROQ_API_KEY=do-arquivo\nGROQ_MODELO="outro"\nDADOS_DIR=\n', encoding="utf-8-sig")
    monkeypatch.delenv("DADOS_DIR", raising=False)

    carregar_env(arquivo)

    assert os.environ["GROQ_API_KEY"] == "chave-de-teste"
    assert os.environ["GROQ_MODELO"] == "outro"
    assert "DADOS_DIR" not in os.environ
    monkeypatch.delenv("GROQ_MODELO")


class BlobFalso:
    """Um arquivo em comum entre servidores. O cache, como no Vercel, pode estar atrasado."""

    def __init__(self):
        self.arquivo = self.no_cache = None
        self.fora_do_ar = False
        self.leituras = self.gravacoes = 0

    def get_blob(self, nome, access):
        assert access == "private" and ARQUIVO in nome
        self.leituras += 1
        if self.fora_do_ar:
            raise BlobServiceNotAvailable()
        conteudo = self.arquivo if nome == SEM_CACHE else self.no_cache
        if conteudo is None:
            raise BlobNotFoundError()
        return SimpleNamespace(body=conteudo)

    def put_blob(self, nome, conteudo, access, content_type, allow_overwrite):
        assert (nome, access, allow_overwrite) == (ARQUIVO, "private", True)
        self.gravacoes += 1
        self.arquivo = conteudo


SEM_CACHE = "https://lojateste.private.blob.vercel-storage.com/investigacoes.json?cache=0"


@pytest.fixture
def blob(monkeypatch):
    falso = BlobFalso()
    monkeypatch.setenv("BLOB_STORE_ID", "store_LojaTeste")
    monkeypatch.setenv("IA_INTERVALO_SEGUNDOS", "0")
    monkeypatch.setattr(armazenamento, "blob", falso)
    return falso


def outro_servidor():
    guardadas = Investigacoes()
    app.dependency_overrides[obter_investigacoes] = lambda: guardadas


def test_blob_guarda_investigacoes_e_contagem_entre_servidores(operacao, groq, blob, monkeypatch, tmp_path):
    monkeypatch.setenv("IA_LIMITE_DIARIO", "1")
    groq(CONSULTA, decisao())
    assert client.post(ROTA).status_code == 200
    assert not (tmp_path / ARQUIVO).exists()

    outro_servidor()  # e o cache ainda não viu a gravação
    resposta = client.post("/api/excecoes/GC0000002/investigar")
    assert resposta.status_code == 429
    assert "limite de investigações de hoje" in resposta.json()["detail"]

    blob.no_cache = blob.arquivo
    outro_servidor()
    assert client.post(ROTA).json()["do_cache"] is True


def test_blob_nao_e_lido_a_cada_chamada_nem_por_cliques_recusados(operacao, groq, blob, monkeypatch):
    monkeypatch.setenv("IA_LIMITE_DIARIO", "0")
    for _ in range(5):
        client.get("/api/excecoes")
        assert client.post(ROTA).status_code == 429

    assert (blob.leituras, blob.gravacoes) == (1, 0)


def test_blob_fora_do_ar_nao_derruba_nem_apaga_o_que_estava_la(operacao, groq, blob):
    blob.fora_do_ar = True
    groq(CONSULTA, decisao())

    assert client.post(ROTA).status_code == 200
    assert client.post(ROTA).json()["do_cache"] is True
    assert blob.gravacoes == 0
