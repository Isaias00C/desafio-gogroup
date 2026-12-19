import io
import json
import os
import urllib.error
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from vercel.blob import BlobNotFoundError, BlobServiceNotAvailable

from agente import cliente_groq, ferramentas, laco, ritmo
from agente.cliente_groq import ChamadaInvalida, FalhaDoGroq, LimiteAtingido
from agente.consultas import CONSULTAS
from agente.laco import RespostaInvalida
from main import app, obter_investigacoes, obter_operacao
from repositories import armazenamento
from repositories.investigacoes_json import ARQUIVO
from scripts.investigar_lote import investigar_lote, pendentes
from services.fila import montar_fila
from services.investigacoes import Investigacoes
from services.operacao import Operacao
from services.pedidos import Rota
from utils.ambiente import carregar_env

client = TestClient(app)
pytestmark = pytest.mark.usefixtures("sem_liberacao")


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
    app.dependency_overrides[obter_operacao] = lambda: dados
    app.dependency_overrides[obter_investigacoes] = Investigacoes
    yield dados
    app.dependency_overrides.clear()


def investigar(operacao, *respostas, guardadas=None):
    """Investiga o extraviado com um modelo simulado. Devolve o resultado e o que o modelo recebeu."""
    simulado = GroqSimulado(*respostas)
    guardada = (guardadas or Investigacoes()).investigar(operacao.excecoes[0], operacao, simulado)
    return guardada, simulado


def revisao_na_api():
    [item] = client.get("/api/pendencias", params={"tipo": "aprovar"}).json()["itens"]
    return item["revisao_ia"]


def test_investiga_e_discorda_da_regra(operacao):
    guardada, simulado = investigar(operacao, CONSULTA, decisao(custo=1, valor_recuperavel=9999))

    assert (guardada["decisao"], operacao.excecoes[0].decisao.acao) == ("reembolsar", "reenviar")
    assert [p["ferramenta"] for p in guardada["passos"]] == [
        "consultar_pedido", "consultar_cliente", "avaliar_opcoes", "registrar_decisao",
    ]
    assert len(simulado.recebidas) == 2
    assert revisao_na_api() == {"concorda": False, "confianca": "media"}


def test_nao_envia_customer_id_nem_a_decisao_da_regra(operacao):
    _, simulado = investigar(operacao, chamada("consultar_dados", consultas=list(CONSULTAS)), decisao())

    enviado = json.dumps(simulado.recebidas, ensure_ascii=False)
    assert "SEGREDO" not in enviado
    assert "customer_id" not in enviado
    assert "decisao_regra" not in enviado
    assert "chave-de-teste" not in enviado


def test_aparece_nas_decisoes_com_o_valor_do_calculo_mas_nao_no_resumo(operacao):
    resumo, impacto = client.get("/api/resumo").json(), client.get("/api/impacto").json()
    investigar(operacao, CONSULTA, decisao(custo=1, valor_recuperavel=9999))

    corpo = client.get("/api/decisoes").json()

    assert corpo["origem"] == {"regra": 1, "ia": 1}
    reembolso = next(d for d in corpo["por_decisao"] if d["codigo"] == "reembolsar")
    assert (reembolso["quantidade"], reembolso["valor_recuperavel"]) == (1, -37.09)
    assert client.get("/api/resumo").json() == resumo
    assert client.get("/api/impacto").json() == impacto


def test_fica_guardada_em_arquivo_local(operacao, tmp_path):
    investigar(operacao, CONSULTA, decisao())

    assert Investigacoes().obter(operacao.excecoes[0])["decisao"] == "reembolsar"
    gravado = (tmp_path / ARQUIVO).read_text(encoding="utf-8")
    assert "SEGREDO" not in gravado and "chave-de-teste" not in gravado


def test_mudanca_na_conta_descarta_o_que_foi_guardado(operacao, criar_pedido):
    investigar(operacao, CONSULTA, decisao())
    [mudou] = montar_fila([criar_pedido(order_id="GC0000001", valor=120.0)])

    assert Investigacoes().revisao(mudou) is None


def test_versao_antiga_do_agente_descarta_o_que_foi_guardado(operacao, tmp_path):
    investigar(operacao, CONSULTA, decisao())
    arquivo = tmp_path / ARQUIVO
    antigo = json.loads(arquivo.read_text(encoding="utf-8"))
    del antigo["investigacoes"]["GC0000001"]["versao"]
    arquivo.write_text(json.dumps(antigo), encoding="utf-8")

    assert revisao_na_api() is None


def test_contradicao_com_os_fatos_pede_nova_tentativa(operacao):
    _, simulado = investigar(operacao, CONSULTA, decisao(diagnostico="O pedido já foi entregue."), decisao())

    assert "NÃO FOI ENTREGUE" in simulado.recebidas[0][0][1]["content"]
    assert "contradiz os dados" in simulado.recebidas[-1][0][-1]["content"]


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
def test_resposta_ruim_tem_uma_segunda_chance(operacao, ruim):
    with pytest.raises(RespostaInvalida):
        investigar(operacao, CONSULTA, ruim, ruim)
    assert Investigacoes().obter(operacao.excecoes[0]) is None

    assert investigar(operacao, CONSULTA, ruim, decisao())[0]["decisao"] == "reembolsar"


def test_o_motivo_da_recusa_volta_para_o_modelo(operacao):
    _, simulado = investigar(operacao, CONSULTA, decisao(decisao="lembrar_pagamento"), decisao())

    ultima = simulado.recebidas[-1][0][-1]
    assert ultima["role"] == "tool"
    assert "reembolsar" in ultima["content"]


def test_nao_decide_sem_consultar(operacao):
    assert investigar(operacao, decisao(), CONSULTA, decisao())[0]["decisao"] == "reembolsar"


def test_para_no_limite_de_passos(operacao):
    simulado = GroqSimulado(*[CONSULTA] * 20)

    with pytest.raises(RespostaInvalida):
        Investigacoes().investigar(operacao.excecoes[0], operacao, simulado)

    assert len(simulado.recebidas) == laco.MAXIMO_DE_CHAMADAS
    assert simulado.recebidas[-1][1] == ferramentas.SO_REGISTRAR


def test_espera_curta_do_groq_e_respeitada(operacao, monkeypatch):
    esperas = []
    monkeypatch.setattr(laco.time, "sleep", esperas.append)

    investigar(operacao, CONSULTA, LimiteAtingido(5), decisao())

    assert esperas == [5]


def test_lote_respeita_o_maximo_e_pula_o_que_ja_foi_feito(operacao, monkeypatch, capsys):
    monkeypatch.setattr(cliente_groq, "conversar", GroqSimulado(CONSULTA, decisao()))
    guardadas = Investigacoes()
    assert [e.pedido.order_id for e in pendentes(operacao, guardadas)] == ["GC0000001"]  # só o que pede aprovação

    assert investigar_lote(operacao, guardadas, ritmo.Ritmo(6), maximo=0) == 0
    assert investigar_lote(operacao, guardadas, ritmo.Ritmo(6), maximo=10) == 1
    assert pendentes(operacao, guardadas) == []
    assert "discorda" in capsys.readouterr().out


def test_lote_para_quando_o_groq_falha_ou_a_cota_acaba(operacao, monkeypatch):
    monkeypatch.setattr(cliente_groq, "conversar", GroqSimulado(FalhaDoGroq()))
    assert investigar_lote(operacao, Investigacoes(), ritmo.Ritmo(6), maximo=10) == 0

    monkeypatch.setattr(cliente_groq, "conversar", GroqSimulado(CONSULTA))
    assert investigar_lote(operacao, Investigacoes(), ritmo.Ritmo(1), maximo=10) == 0


def test_ritmo_espera_o_limite_por_minuto_e_conta_o_gasto(monkeypatch):
    relogio, esperas = [0.0], []

    def dormir(segundos):
        esperas.append(segundos)
        relogio[0] += segundos

    monkeypatch.setattr(ritmo, "time", SimpleNamespace(monotonic=lambda: relogio[0], sleep=dormir))
    grande = {"usage": {"prompt_tokens": 6000, "completion_tokens": 1500, "total_tokens": 7500}}
    monkeypatch.setattr(cliente_groq, "conversar", GroqSimulado(LimiteAtingido(7), grande, grande))
    compassado = ritmo.Ritmo(3)

    compassado([], [], "required", 60)
    compassado([], [], "required", 60)

    assert esperas == [7, 60]
    assert (compassado.chamadas, compassado.tokens_de_entrada, compassado.tokens_de_saida) == (3, 12000, 3000)
    with pytest.raises(ritmo.CotaDoScript):
        compassado([], [], "required", 60)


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
    """O site publicado só lê o Blob."""

    def __init__(self):
        self.arquivo = None
        self.fora_do_ar = False
        self.leituras = 0

    def get_blob(self, nome, access):
        assert (nome, access) == (ARQUIVO, "private")
        self.leituras += 1
        if self.fora_do_ar:
            raise BlobServiceNotAvailable()
        if self.arquivo is None:
            raise BlobNotFoundError()
        return SimpleNamespace(body=self.arquivo)

    def put_blob(self, *_args, **_kwargs):
        raise AssertionError("Nada pode ser gravado no Blob")


@pytest.fixture
def blob(monkeypatch):
    falso = BlobFalso()
    monkeypatch.setenv("BLOB_STORE_ID", "store_LojaTeste")
    monkeypatch.setattr(armazenamento, "blob", falso)
    return falso


def test_no_site_publicado_le_o_blob_sem_gravar_e_sem_ler_a_cada_chamada(operacao, blob, monkeypatch, tmp_path):
    monkeypatch.delenv("BLOB_STORE_ID")
    investigar(operacao, CONSULTA, decisao())
    blob.arquivo = (tmp_path / ARQUIVO).read_bytes()
    monkeypatch.setenv("BLOB_STORE_ID", "store_LojaTeste")
    guardadas = Investigacoes()
    app.dependency_overrides[obter_investigacoes] = lambda: guardadas

    for _ in range(3):
        assert revisao_na_api() == {"concorda": False, "confianca": "media"}

    assert blob.leituras == 1


@pytest.mark.parametrize("problema", ["sem arquivo", "fora do ar", "ilegivel"])
def test_blob_com_problema_nao_derruba_a_pagina(operacao, blob, problema):
    blob.fora_do_ar = problema == "fora do ar"
    blob.arquivo = b"{" if problema == "ilegivel" else None

    assert revisao_na_api() is None
