"""Os dois provedores pelo LangChain, a troca entre eles e o teto de gasto. Nada sai pela rede.

O transporte HTTP é trocado por um falso, então os SDKs de verdade montam o pedido e leem a resposta.
"""

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import httpx2
import pytest

from agente import analise, provedores, ritmo
from agente.provedores import ChamadaInvalida, FalhaDoModelo, LimiteAtingido, SemChave
from agente.roteador import Medidor, Roteador, TetoDeGasto, custo_usd, ler_provedor, ler_teto
from repositories import uso_do_modelo
from services.analises import Analises, montar_contexto
from services.fila import montar_fila
from services.premissas import COTA_DO_GROQ
from services.regras import carregar_regras

MENSAGENS = [{"role": "system", "content": "Instruções."}, {"role": "user", "content": "Pedido T1."}]
FERRAMENTAS = [{
    "type": "function",
    "function": {
        "name": "registrar",
        "description": "Registra.",
        "parameters": {"type": "object", "properties": {"a": {"type": "string"}}, "required": ["a"]},
    },
}]
ESCOLHA = {"type": "function", "function": {"name": "registrar"}}


def do_groq(entrada=100, saida=20, argumentos='{"a": "x"}'):
    chamada = {"id": "c1", "type": "function", "function": {"name": "registrar", "arguments": argumentos}}
    return 200, {
        "id": "1", "object": "chat.completion", "created": 0, "model": "openai/gpt-oss-120b",
        "choices": [{
            "index": 0, "finish_reason": "tool_calls",
            "message": {"role": "assistant", "content": None, "tool_calls": [chamada]},
        }],
        "usage": {"prompt_tokens": entrada, "completion_tokens": saida, "total_tokens": entrada + saida},
    }, {}


def da_anthropic(entrada=1000, saida=500, ferramenta=True):
    blocos = [{"type": "thinking", "thinking": "", "signature": "assinatura"}]
    blocos.append(
        {"type": "tool_use", "id": "toolu_1", "name": "registrar", "input": {"a": "x"}}
        if ferramenta
        else {"type": "text", "text": "só texto"}
    )
    return 200, {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5", "content": blocos,
        "stop_reason": "tool_use", "stop_sequence": None,
        "usage": {"input_tokens": entrada, "output_tokens": saida},
    }, {}


def recusa(status, codigo="rate_limit_exceeded", mensagem="", **cabecalhos):
    return status, {"error": {"code": codigo, "type": codigo, "message": mensagem}}, cabecalhos


POR_MINUTO = recusa(429, mensagem="Limit reached on tokens per minute (TPM)", **{"retry-after": "7.2"})
POR_DIA = recusa(429, mensagem="Limit reached on tokens per day (TPD)", **{"retry-after": "45"})


class Rede:
    """Responde na ordem e guarda o que os SDKs mandaram. O Groq usa o httpx e a Anthropic, o httpx2."""

    def __init__(self):
        self.respostas, self.pedidos = [], []

    def __call__(self, biblioteca, pedido):
        self.pedidos.append((pedido.url.host, json.loads(pedido.content)))
        status, corpo, cabecalhos = self.respostas.pop(0)
        return biblioteca.Response(status, json=corpo, headers=cabecalhos, request=pedido)

    @property
    def destinos(self):
        return [host.split(".")[1] for host, _ in self.pedidos]


@pytest.fixture
def rede(monkeypatch):
    falsa = Rede()
    for biblioteca in (httpx, httpx2):
        responder = lambda _, pedido, biblioteca=biblioteca: falsa(biblioteca, pedido)
        monkeypatch.setattr(biblioteca.HTTPTransport, "handle_request", responder)
    return falsa


@pytest.fixture
def com_as_duas_chaves(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "outra-chave-de-teste")


def chamar(roteador):
    return roteador(MENSAGENS, FERRAMENTAS, ESCOLHA, 30)


def test_o_groq_recebe_o_pedido_e_a_resposta_volta_no_formato_do_agente(rede):
    rede.respostas = [do_groq()]

    resposta = provedores.conversar_groq(MENSAGENS, FERRAMENTAS, ESCOLHA, 30, esforco="low")

    [(_, corpo)] = rede.pedidos
    assert (corpo["model"], corpo["reasoning_effort"], corpo["temperature"]) == ("openai/gpt-oss-120b", "low", 0.3)
    assert corpo["tool_choice"] == ESCOLHA and corpo["max_completion_tokens"] == 2500
    [chamada] = resposta["choices"][0]["message"]["tool_calls"]
    assert (chamada["function"]["name"], json.loads(chamada["function"]["arguments"])) == ("registrar", {"a": "x"})
    assert resposta["usage"] == {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}
    assert (resposta["provedor"], resposta["modelo"]) == ("groq", "openai/gpt-oss-120b")


def test_o_claude_vai_sem_parametros_recusados_e_com_escolha_auto(rede, com_as_duas_chaves):
    rede.respostas = [da_anthropic()]

    resposta = provedores.conversar_anthropic(MENSAGENS, FERRAMENTAS, ESCOLHA, 30)

    [(_, corpo)] = rede.pedidos
    assert corpo["model"] == "claude-haiku-5-5"
    assert not {"temperature", "top_p", "top_k", "thinking"} & set(corpo)
    assert corpo["tool_choice"] == {"type": "auto"} and corpo["tools"][0]["strict"] is True
    assert corpo["output_config"] == {"effort": "medium"}
    assert "chamando a ferramenta registrar" in json.dumps(corpo["system"], ensure_ascii=False)
    assert resposta["usage"]["total_tokens"] == 1500 and resposta["provedor"] == "anthropic"


def test_o_raciocinio_do_claude_volta_na_chamada_seguinte_e_nao_vai_para_o_groq(rede, com_as_duas_chaves):
    rede.respostas = [da_anthropic(), da_anthropic(), do_groq()]
    primeira = provedores.conversar_anthropic(MENSAGENS, FERRAMENTAS, "required", 30)
    chamadas = primeira["choices"][0]["message"]["tool_calls"]
    conversa = [
        *MENSAGENS,
        {"role": "assistant", "content": "", "tool_calls": chamadas},
        {"role": "tool", "tool_call_id": chamadas[0]["id"], "name": "registrar", "content": "Corrija."},
    ]

    provedores.conversar_anthropic(conversa, FERRAMENTAS, "required", 30)
    provedores.conversar_groq(conversa, FERRAMENTAS, "required", 30)

    assert [b["type"] for b in rede.pedidos[1][1]["messages"][1]["content"]] == ["thinking", "tool_use"]
    assert "assinatura" not in json.dumps(rede.pedidos[2][1])


class ClaudeQueConfereOPassado:
    """Como a API: recusa com 400 o raciocínio devolvido se algo antes dele mudou."""

    def __init__(self, *entradas):
        self.entradas, self.pedidos, self.origem = list(entradas), [], {}

    def __call__(self, pedido):
        corpo = json.loads(pedido.content)
        self.pedidos.append(corpo)
        for posicao, mensagem in enumerate(corpo["messages"]):
            for bloco in mensagem["content"] if isinstance(mensagem["content"], list) else []:
                if bloco["type"] == "thinking":
                    antes = (corpo["system"], corpo["tools"], corpo["messages"][:posicao])
                    if self.origem[bloco["signature"]] != antes:
                        return self._responder(pedido, 400, {"error": {"type": "invalid_request_error"}})
        numero = f"a{len(self.pedidos)}"
        self.origem[numero] = (corpo["system"], corpo["tools"], corpo["messages"])
        nome, argumentos = self.entradas.pop(0)
        status, resposta, _ = da_anthropic()
        resposta["content"] = [
            {"type": "thinking", "thinking": "", "signature": numero},
            {"type": "tool_use", "id": f"toolu_{numero}", "name": nome, "input": argumentos},
        ]
        return self._responder(pedido, status, resposta)

    def _responder(self, pedido, status, corpo):
        return httpx2.Response(status, json=corpo, request=pedido)


@pytest.mark.parametrize("quase_iguais", [True, False])
def test_mudar_a_ferramenta_pedida_nao_mexe_no_que_o_claude_ja_viu(
    criar_pedido, monkeypatch, com_as_duas_chaves, quase_iguais
):
    """Consultar, consultar de novo, registrar errado e corrigir: a ferramenta pedida muda no caminho."""
    monkeypatch.setattr(analise, "DIFERENCA_PEQUENA", 1e9 if quase_iguais else 0.0)
    claude = ClaudeQueConfereOPassado(
        ("consultar_dados", {"consultas": ["investigar_causa"]}),
        ("consultar_dados", {"consultas": ["buscar_casos_parecidos"]}),
        ("registrar_decisao", {}),
        ("registrar_decisao", {}),
    )
    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", claude)
    fila = tuple(montar_fila([criar_pedido(order_id="T1", valor=80.0)]))
    contexto = montar_contexto(fila, carregar_regras(), rotas={})

    guardada = Analises().analisar(fila[0], contexto, provedores.conversar_anthropic)

    assert len(claude.pedidos) == 4 and len(guardada["consultas"]) == 2 and len(guardada["recusas"]) == 2
    ultimo = claude.pedidos[2]["messages"][-1]["content"]
    assert [b["type"] for b in ultimo] == ["tool_result", "text"] and "registrar_decisao" in ultimo[1]["text"]


def test_sem_chamada_de_ferramenta_a_lista_vem_vazia(rede, com_as_duas_chaves):
    rede.respostas = [da_anthropic(ferramenta=False)]

    resposta = provedores.conversar_anthropic(MENSAGENS, FERRAMENTAS, ESCOLHA, 30)

    assert resposta["choices"][0]["message"] == {"role": "assistant", "content": "só texto", "tool_calls": []}


@pytest.mark.parametrize(
    ("resposta", "esperado"),
    [
        (POR_MINUTO, LimiteAtingido),
        (recusa(400, "tool_use_failed"), ChamadaInvalida),
        (recusa(401, "invalid_api_key", "chave-de-teste"), FalhaDoModelo),
        (recusa(500, "server_error"), FalhaDoModelo),
    ],
)
def test_erros_viram_os_nossos_sem_expor_a_chave_e_sem_repetir(rede, caplog, resposta, esperado):
    rede.respostas = [resposta]

    with pytest.raises(esperado) as erro:
        provedores.conversar_groq(MENSAGENS, FERRAMENTAS, ESCOLHA, 30)

    assert len(rede.pedidos) == 1
    assert "chave-de-teste" not in caplog.text + str(erro.value)


@pytest.mark.parametrize(
    ("resposta", "diario", "espera"),
    [
        (POR_MINUTO, False, 8),
        (POR_DIA, True, 45),
        (recusa(429, mensagem="requests per day (RPD)"), True, None),
        (recusa(429, **{"retry-after": "120"}), False, 120),
        (recusa(429, **{"retry-after": "121"}), True, 121),
        (recusa(429, **{"retry-after": "2", "x-ratelimit-remaining-requests": "0"}), True, 2),
    ],
)
def test_distingue_o_limite_do_dia_do_limite_por_minuto(rede, resposta, diario, espera):
    rede.respostas = [resposta]

    with pytest.raises(LimiteAtingido) as limite:
        provedores.conversar_groq(MENSAGENS, FERRAMENTAS, ESCOLHA, 30)

    assert (limite.value.diario, limite.value.esperar_segundos) == (diario, espera)


def test_os_testes_nao_chegam_a_rede(com_as_duas_chaves):
    """Os SDKs embrulham o erro do bloqueio: ele precisa estar na causa, e não um 401 de verdade."""
    for chamar_provedor in (provedores.conversar_groq, provedores.conversar_anthropic):
        with pytest.raises(FalhaDoModelo) as falha:
            chamar_provedor(MENSAGENS, FERRAMENTAS, ESCOLHA, 30)
        causa = falha.value.__context__
        while causa.__cause__ is not None:
            causa = causa.__cause__
        assert "usar a rede" in str(causa)


def test_sem_chave_nao_chama(monkeypatch, rede):
    monkeypatch.delenv("GROQ_API_KEY")
    with pytest.raises(SemChave):
        chamar(Roteador())
    with pytest.raises(SemChave):
        provedores.conversar_anthropic(MENSAGENS, FERRAMENTAS, ESCOLHA, 30)
    assert rede.pedidos == []


# Troca de provedor


def test_cota_do_dia_troca_para_o_claude_e_nao_volta(rede, com_as_duas_chaves):
    rede.respostas = [POR_DIA, da_anthropic(), da_anthropic()]
    roteador = Roteador()

    assert [chamar(roteador)["provedor"], chamar(roteador)["provedor"]] == ["anthropic", "anthropic"]
    assert rede.destinos == ["groq", "anthropic", "anthropic"]
    assert roteador.gasto_usd == pytest.approx(2 * (1000 * 0.10 + 500 * 0.50) / 1_000_000)


def test_limite_por_minuto_nao_troca(rede, com_as_duas_chaves):
    rede.respostas = [POR_MINUTO]
    roteador = Roteador()

    with pytest.raises(LimiteAtingido):
        chamar(roteador)

    assert (roteador.ativo, rede.destinos) == ("groq", ["groq"])


@pytest.mark.parametrize(("escolha", "chave"), [("auto", None), ("groq", "outra-chave-de-teste")])
def test_sem_chave_do_claude_ou_so_com_groq_para_como_antes(monkeypatch, rede, escolha, chave):
    if chave:
        monkeypatch.setenv("ANTHROPIC_API_KEY", chave)
    rede.respostas = [POR_DIA]

    with pytest.raises(LimiteAtingido):
        chamar(Roteador(escolha))

    assert rede.destinos == ["groq"]


def test_so_anthropic_nao_passa_pelo_groq(monkeypatch, rede, com_as_duas_chaves):
    monkeypatch.setenv("LLM_PROVEDOR", "anthropic")
    rede.respostas = [da_anthropic()]

    chamar(Roteador())

    assert rede.destinos == ["anthropic"]


@pytest.mark.parametrize("usado", [("chamadas_por_dia", 0), ("tokens_por_dia", 1)])
def test_o_limite_do_dia_da_aplicacao_troca_antes_de_o_groq_recusar(monkeypatch, rede, com_as_duas_chaves, usado):
    campo, _ = usado
    hoje = (COTA_DO_GROQ[campo], 0) if campo == "chamadas_por_dia" else (0, COTA_DO_GROQ[campo])
    monkeypatch.setattr(uso_do_modelo, "ler_hoje", lambda: hoje)
    rede.respostas = [da_anthropic()]

    chamar(Roteador())

    assert rede.destinos == ["anthropic"]


def test_o_uso_do_groq_fica_somado_por_dia(rede):
    rede.respostas = [do_groq(100, 20), do_groq(200, 30)]
    roteador = Roteador()

    chamar(roteador)
    chamar(roteador)

    assert uso_do_modelo.ler_hoje() == (2, 350)


def test_o_teto_de_gasto_barra_a_chamada_que_poderia_passar(rede, com_as_duas_chaves):
    pior = custo_usd("claude-haiku-5-5", provedores.estimar_tokens(MENSAGENS, FERRAMENTAS) * 4 // 3, 8000)
    rede.respostas = [da_anthropic(entrada=1000, saida=8000)]
    roteador = Roteador("anthropic", teto_usd=pior * 1.5)

    chamar(roteador)
    with pytest.raises(TetoDeGasto) as parada:
        chamar(roteador)

    assert parada.value.diario and len(rede.pedidos) == 1
    assert roteador.gasto_usd <= roteador.teto_usd


def test_teto_zero_nao_gasta(rede, com_as_duas_chaves):
    with pytest.raises(TetoDeGasto):
        chamar(Roteador("anthropic", teto_usd=0))
    assert rede.pedidos == []


@pytest.mark.parametrize(
    ("valor", "teto"), [("", 3.0), ("1,5", 1.5), ("0", 0.0), ("-1", 0.0), ("muito", 0.0), ("inf", 0.0), ("nan", 0.0)]
)
def test_le_o_teto_e_na_duvida_nao_gasta(monkeypatch, valor, teto):
    monkeypatch.setenv("ANTHROPIC_TETO_USD", valor)
    assert ler_teto() == teto


@pytest.mark.parametrize(("valor", "escolha"), [("", "auto"), ("Anthropic", "anthropic"), ("claude", "groq")])
def test_le_o_provedor_e_na_duvida_fica_no_gratis(monkeypatch, valor, escolha):
    monkeypatch.setenv("LLM_PROVEDOR", valor)
    assert ler_provedor() == escolha


def test_o_medidor_guarda_o_provedor_o_modelo_os_tokens_e_o_custo(rede, com_as_duas_chaves):
    rede.respostas = [POR_DIA, da_anthropic()]
    medidor = Medidor(Roteador())

    chamar(medidor)

    assert medidor.registro() == {
        "provedor": "anthropic",
        "modelo": "claude-haiku-5-5",
        "tokens": {"entrada": 1000, "saida": 500},
        "custo_usd": 0.00035,
    }


def test_o_ritmo_por_minuto_so_vale_para_o_groq(monkeypatch):
    esperas = []
    monkeypatch.setattr(ritmo, "time", SimpleNamespace(monotonic=lambda: 0.0, sleep=esperas.append))
    grande = {"usage": {"total_tokens": 9000}}

    class NaAnthropic:
        ativo = "anthropic"

        def __call__(self, *_):
            return grande

    compassado = ritmo.Ritmo(3, conversar=NaAnthropic())
    for _ in range(3):
        compassado([], [], "required", 60)

    assert esperas == []


def test_o_ritmo_nao_espera_pelo_limite_do_dia(monkeypatch):
    def acabou(*_):
        raise LimiteAtingido(30, diario=True)

    monkeypatch.setattr(ritmo, "time", SimpleNamespace(monotonic=lambda: 0.0, sleep=pytest.fail))

    with pytest.raises(LimiteAtingido):
        ritmo.Ritmo(3, conversar=acabou)([], [], "required", 60)


def test_o_servidor_e_os_scripts_sobem_sem_carregar_o_langchain():
    codigo = (
        "import sys, main, scripts.analisar_pedidos, scripts.executar_agente; "
        "sys.exit(any(m.startswith(('langchain', 'groq', 'anthropic')) for m in sys.modules))"
    )
    pasta = Path(__file__).resolve().parents[1]

    assert subprocess.run([sys.executable, "-c", codigo], cwd=pasta, check=False).returncode == 0


def test_toda_ferramenta_cabe_no_modo_estrito():
    """O modo estrito recusa a chamada inteira se um objeto for aberto ou se houver limite de tamanho."""
    from agente import executor, ferramentas, leituras, padroes, plano, redacao

    todas = [
        analise.CONSULTAR, analise.ferramenta(["reenviar"]), *ferramentas.montar_ferramentas(["reenviar"]),
        *executor.FERRAMENTAS, *(leituras.montar_ferramenta(t) for t in leituras.SITUACOES),
        *padroes.montar_ferramentas(["extravio"]), *plano._ferramentas(["extravio"]), redacao.FERRAMENTA,
    ]

    def conferir(esquema):
        assert set(esquema) <= {
            "type", "properties", "required", "additionalProperties", "items", "enum", "anyOf", "description"
        }
        if esquema.get("type") == "object":
            assert esquema["additionalProperties"] is False and set(esquema["required"]) == set(esquema["properties"])
        filhos = [*esquema.get("properties", {}).values(), *esquema.get("anyOf", [])]
        for filho in [*filhos, esquema["items"]] if "items" in esquema else filhos:
            conferir(filho)

    for ferramenta in todas:
        conferir(ferramenta["function"]["parameters"])
