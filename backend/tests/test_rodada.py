"""A rodada diária: ordem dos casos, envio simulado, teto do dia, Blob falso e log sem dado.

Registros inventados, modelo falso e Blob falso.
"""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
import httpx2
from vercel.blob import BlobAccessError, BlobNotFoundError, BlobServiceNotAvailable, BlobUnknownError

from agente import analise
from agente.provedores import FalhaDoModelo, LimiteAtingido
from repositories import armazenamento, correio
from repositories.andamento_json import Andamento
from repositories.analises_json import ArquivoDeAnalises
from repositories.execucoes_json import ArquivoDeExecucoes
from repositories.rodada_json import ArquivoDaRodada
from scripts import rodada
from services import analises, limites
from services.analises import Analises, montar_contexto
from services.analises_na_tela import AnalisesNaTela, listar
from services.fila import dependem_de_pessoa, montar_fila
from services.regras import Regras, carregar_regras

SECRETO = "SEGREDO"


class BlobFalso:
    def __init__(self):
        self.arquivos: dict[str, bytes] = {}
        self.gravacoes: list[str] = []
        self.fora_do_ar = False
        self.falhas: list[Exception] = []  # uma por tentativa de gravar, na ordem
        self.quebrar = lambda nome: None  # pode levantar um erro ao gravar `nome`
        self.esperas: list[float] = []

    def get_blob(self, nome, access):
        assert access == "private"
        if self.fora_do_ar:
            raise BlobServiceNotAvailable()
        if nome not in self.arquivos:
            raise BlobNotFoundError()
        return SimpleNamespace(body=self.arquivos[nome])

    def put_blob(self, nome, conteudo, **opcoes):
        assert opcoes["access"] == "private" and opcoes["allow_overwrite"]
        if self.falhas:
            raise self.falhas.pop(0)
        self.quebrar(nome)
        self.gravacoes.append(nome)
        self.arquivos[nome] = bytes(conteudo)


@pytest.fixture
def blob(monkeypatch):
    falso = BlobFalso()
    monkeypatch.setattr(armazenamento, "blob", falso)
    monkeypatch.setattr(armazenamento, "esperar", falso.esperas.append)
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "token-de-teste")
    return falso


@pytest.fixture
def pedidos(criar_pedido, monkeypatch):
    lista = [
        criar_pedido(order_id=f"{SECRETO}{i}", customer_id=f"C{i}", valor=80.0 + i) for i in range(1, 13)
    ]
    monkeypatch.setattr(rodada, "carregar", lambda: (lista, {}))
    monkeypatch.setattr(rodada, "carregar_env", lambda: None)
    return lista


class Modelo:
    """Decide o que a regra decide, para o pedido citado nos fatos."""

    def __init__(self, fila, ate=1000, erro=None, acao=None):
        self.fila = {e.pedido.order_id: e for e in fila}
        self.ate, self.acao, self.atendidos = ate, acao, []
        self.erro = erro or LimiteAtingido(None, diario=True)

    def __call__(self, mensagens, ferramentas, escolha, tempo_limite):
        if len(self.atendidos) >= self.ate:
            raise self.erro
        order_id = next(o for o in sorted(self.fila, key=len, reverse=True) if f"Pedido {o}," in mensagens[1]["content"])
        self.atendidos.append(order_id)
        decisao = {
            "alarme_falso": False,
            "diagnostico": "O pedido foi extraviado.",
            "acao": self.acao or self.fila[order_id].decisao.acao,
            "justificativa": "Reenviar resolve o problema.",
            "confianca": "alta",
            "passar_para_pessoa": False,
            "motivo_para_pessoa": "",
            "mensagem": {
                "destinatario": "cd",
                "assunto": f"Pedido {order_id}",
                "texto": f"Enviar de novo o produto do pedido {order_id} e confirmar quando sair.\n\nEquipe de Operações",
            },
        }
        chamada = {"id": "c1", "type": "function", "function": {
            "name": "registrar_decisao", "arguments": json.dumps(decisao, ensure_ascii=False),
        }}
        # Poucos tokens: assim o ritmo por minuto não faz o teste esperar.
        return {"choices": [{"message": {"tool_calls": [chamada]}}], "usage": {"total_tokens": 1}}


def guardadas(blob):
    return json.loads(blob.arquivos["analises.json"])["analises"]


def test_no_blob_grava_as_analises_o_envio_simulado_e_quando_rodou(blob, pedidos, tmp_path, monkeypatch):
    monkeypatch.setattr(correio, "enviar", lambda *_: pytest.fail("A rodada não manda e-mail"))
    fila = tuple(montar_fila(pedidos))
    modelo = Modelo(fila)

    feitos, parada, sobrou = rodada.rodar(modelo, no_blob=True)

    assert (feitos, parada, sobrou) == (12, None, False)
    assert len(modelo.atendidos) == 12  # o envio não chama o modelo de novo
    todas = guardadas(blob)
    assert {g["envio"]["modo"] for g in todas.values()} == {"simulado"}
    assert blob.gravacoes.count("analises.json") <= 3  # em lote: o Blob limita as gravações
    assert not (tmp_path / "analises.json").exists()
    site = ArquivoDaRodada()  # como o site lê: do Blob, sem gravar
    assert site.ultima()["analisados_na_rodada"] == 12 and site.ultima()["quando"].endswith("Z")
    vistas = AnalisesNaTela().ler(fila, carregar_regras())
    tela = listar(vistas, ultima_rodada=site.ultima())
    assert tela["contagem"] == {"analisados": 12, "passou": 12, "precisa_de_voce": 0, "pela_politica": 0}
    assert tela["itens"][0]["envio"]["modo"] == "simulado" and tela["ultima_rodada"] == site.ultima()


def test_primeiro_a_lista_de_hoje_e_depois_o_resto_pulando_o_feito(blob, criar_pedido, monkeypatch):
    lista = [criar_pedido(order_id="T1", customer_id="C1", valor=80.0),
             criar_pedido(order_id="T2", customer_id="C2", valor=900.0),
             criar_pedido(order_id="T3", customer_id="C3", tipo="endereco_divergente")]
    monkeypatch.setattr(rodada, "carregar", lambda: (lista, {}))
    fila = tuple(montar_fila(lista))
    contexto = montar_contexto(fila, carregar_regras())
    hoje = [e.pedido.order_id for e in dependem_de_pessoa(fila)]

    hoje = [e.pedido.order_id for e in dependem_de_pessoa(AnalisesNaTela().aplicar(fila, contexto.regras))]

    ordem = [e.pedido.order_id for e in rodada.escolher(fila, contexto, Analises())]

    assert ordem[: len(hoje)] == hoje and sorted(ordem) == ["T1", "T2", "T3"]


def test_para_na_cota_grava_o_que_fez_e_a_proxima_rodada_continua(blob, pedidos, capsys):
    fila = tuple(montar_fila(pedidos))

    feitos, parada, sobrou = rodada.rodar(Modelo(fila, ate=5), no_blob=True)

    assert (feitos, sobrou) == (5, True) and isinstance(parada, LimiteAtingido)
    assert sum(g.get("envio") is not None for g in guardadas(blob).values()) == 5
    enviados = {o: g["envio"] for o, g in guardadas(blob).items() if g.get("envio")}

    segundo = Modelo(fila)
    assert rodada.rodar(segundo, no_blob=True)[0] == 7
    assert not set(segundo.atendidos) & set(enviados)
    assert all(guardadas(blob)[o]["envio"] == envio for o, envio in enviados.items())
    assert "cota do dia acabou" in capsys.readouterr().out


def test_o_teto_soma_todas_as_rodadas_e_nao_recomeca_no_dia_seguinte(pedidos, monkeypatch):
    fila = tuple(montar_fila(pedidos))
    custo = fila[0].opcoes[0].custo
    apertado = replace(carregar_regras(), teto_por_dia=round(sum(e.opcoes[0].custo for e in fila[:3]), 2))
    monkeypatch.setattr(rodada, "carregar_regras", lambda: apertado)
    assert custo > 0

    rodada.rodar(Modelo(fila, ate=2), no_blob=False)
    rodada.rodar(Modelo(fila), no_blob=False)

    def enviados():
        todas = ArquivoDeAnalises(analise.VERSAO).ler()
        return [g for g in todas.values() if g.get("envio")], todas

    saidos, todas = enviados()
    assert sum(g["envio"]["custo"] for g in saidos) <= apertado.teto_por_dia
    barrados = [g for g in todas.values() if g["resultado"] == "barrado"]
    assert barrados and all([t["codigo"] for t in g["travas"]] == ["teto_do_dia"] for g in barrados)
    assert all(g["resultado"] == "executado" for g in saidos)

    monkeypatch.setattr(analises, "_agora", lambda: "2027-01-02T12:00:00Z")  # outro dia do calendário
    rodada.rodar(Modelo(fila), no_blob=False)
    assert len(enviados()[0]) == len(saidos)


def test_comparar_limites_parte_do_zero_e_a_linha_em_uso_e_a_do_site(pedidos, monkeypatch):
    fila, regras = tuple(montar_fila(pedidos)), carregar_regras()
    um = round(max(e.opcoes[0].custo for e in fila), 2)  # cabe uma ação, e não as doze
    monkeypatch.setattr(limites, "TETOS_COMPARADOS", (um,))
    rodada.rodar(Modelo(fila), no_blob=False)  # com o limite em uso, tudo já saiu
    leitor = AnalisesNaTela()

    menor, em_uso = leitor.comparar_limites(fila, regras)["limites"]

    assert (menor["atual"], em_uso["atual"], em_uso["teto_por_dia"]) == (False, True, regras.teto_por_dia)
    assert (em_uso["resolvidos"], em_uso["do_time"]) == (12, 0)
    assert menor["resolvidos"] == 1 and menor["do_time"] == 11 and 0 < menor["gasto"] <= um  # os envios não contam
    assert menor["horas_time"] > em_uso["horas_time"] == 0
    assert leitor.comparar_limites(fila, regras) is leitor.comparar_limites(fila, regras)


def test_sem_regras_validas_nao_ha_o_que_comparar(pedidos):
    fila = tuple(montar_fila(pedidos))
    assert len(AnalisesNaTela().comparar_limites(fila, Regras(problema="x"))["limites"]) == 1


def test_com_casos_a_rodada_passa_da_lista_de_hoje(pedidos, monkeypatch):
    fila = tuple(montar_fila(pedidos))
    # A política já decidiu tudo e nada depende do time: sem `completar`, não há o que analisar.
    monkeypatch.setattr(AnalisesNaTela, "ler", lambda *_: {p.order_id: {} for p in pedidos})
    monkeypatch.setattr(AnalisesNaTela, "aplicar", lambda _self, f, _regras: f)
    monkeypatch.setattr(rodada, "dependem_de_pessoa", lambda _fila: [])
    contexto = montar_contexto(fila, carregar_regras())

    assert rodada.escolher(fila, contexto, Analises()) == []
    todos = rodada.escolher(fila, contexto, Analises(), completar=True)
    assert len(todos) == 12 and all(any(e is original for original in fila) for e in todos)

    pedidas = []
    monkeypatch.setenv("LLM_PROVEDOR", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "chave-de-teste")
    for etapa in ("investigar_padroes", "escrever_politica", "planejar_sem_parar"):
        monkeypatch.setattr(rodada, etapa, lambda *_: None)
    monkeypatch.setattr(rodada, "rodar", lambda c, _b, m, completar: pedidas.append((c.ativo, m, completar)) or (0, None, False))
    assert rodada.main(["--casos", "500"]) == rodada.main([]) == 0
    assert pedidas == [("anthropic", 500, True), ("anthropic", None, False)]


def test_a_ia_pode_discordar_da_regra_e_as_travas_continuam(pedidos):
    fila = tuple(montar_fila(pedidos))
    excecao = next(e for e in fila if e.decisao.acao == "reenviar")
    contexto = montar_contexto(fila, carregar_regras())
    Analises().analisar(excecao, contexto, Modelo(fila))
    arquivo = ArquivoDeAnalises(analise.VERSAO)
    order_id = excecao.pedido.order_id
    arquivo.guardar(order_id, {**arquivo.ler()[order_id], "acao": "reembolsar", "mensagem": None})

    vista = AnalisesNaTela().ler(fila, carregar_regras())[order_id]

    assert vista["situacao"] == "precisa_de_voce" and not vista["concorda_com_regra"]
    assert [t["codigo"] for t in vista["travas"]] == ["reembolso_acima_do_limite", "custa_mais"]


def test_o_que_ja_saiu_nao_volta_e_outra_acao_nao_sai(pedidos):
    fila = tuple(montar_fila(pedidos))
    rodada.rodar(Modelo(fila), no_blob=False)
    arquivo = ArquivoDeAnalises(analise.VERSAO)
    order_id, gravada = next((o, g) for o, g in arquivo.ler().items() if g.get("envio"))
    regras = replace(carregar_regras(), limite_valor_em_risco=0)  # limite novo depois do envio

    assert AnalisesNaTela().ler(fila, regras)[order_id]["situacao"] == "passou"

    outra = "reembolsar"  # a enviada foi o reenvio
    arquivo.guardar(order_id, {**gravada, "acao": outra, "mensagem": None})
    vista = AnalisesNaTela().ler(fila, carregar_regras())[order_id]
    assert "ja_enviado" in [t["codigo"] for t in vista["travas"]]


def test_o_agente_marca_o_pedido_enquanto_analisa(pedidos, tmp_path):
    fila = tuple(montar_fila(pedidos))
    modelo, vistos = Modelo(fila), []

    def conversar(*argumentos):
        vistos.append(Andamento().pedidos())
        return modelo(*argumentos)

    rodada.rodar(conversar, no_blob=False, maximo=2)

    assert vistos == [[o] for o in modelo.atendidos] and Andamento().pedidos() == []


def test_a_marca_sai_quando_a_analise_falha_e_a_velha_e_ignorada(tmp_path, blob):
    with pytest.raises(ValueError):
        with Andamento(True).marcado("T1"):
            assert Andamento().pedidos() == ["T1"]
            raise ValueError
    marcas = Andamento(True)
    with marcas.marcado("T2"):
        pass
    marcas.encerrar()
    assert Andamento().pedidos() == []
    velha = (datetime.now(UTC) - timedelta(minutes=10)).isoformat()
    blob.arquivos["andamento.json"] = json.dumps({"andamento": {"T3": velha}}).encode()
    assert Andamento().pedidos() == []


def test_o_que_o_executor_ja_mandou_nao_e_registrado_de_novo(pedidos):
    fila = tuple(montar_fila(pedidos))
    primeiro = fila[0].pedido.order_id
    ArquivoDeExecucoes(2).guardar(primeiro, {"versao": 2, "acao": "confirmar_endereco", "resultado": "enviado"})

    rodada.rodar(Modelo(fila), no_blob=False)

    assert "envio" not in ArquivoDeAnalises(analise.VERSAO).ler()[primeiro]


def test_uma_falha_passageira_ao_gravar_tenta_de_novo(blob):
    blob.falhas = [BlobUnknownError(), httpx2.ConnectError("caiu")]

    armazenamento.gravar_no_blob("analises.json", b"{}")

    assert blob.arquivos["analises.json"] == b"{}"
    assert blob.esperas == list(armazenamento.ESPERAS_ENTRE_TENTATIVAS)


def test_a_falha_que_continua_desiste_depois_das_tentativas(blob):
    blob.falhas = [BlobUnknownError() for _ in range(5)]

    with pytest.raises(armazenamento.ArquivoIndisponivel):
        armazenamento.gravar_no_blob("analises.json", b"{}")

    assert len(blob.falhas) == 5 - (len(armazenamento.ESPERAS_ENTRE_TENTATIVAS) + 1)
    assert "analises.json" not in blob.arquivos


def test_a_falha_que_nao_passa_sozinha_nao_tenta_de_novo(blob):
    blob.falhas = [BlobAccessError(), BlobUnknownError()]

    with pytest.raises(armazenamento.ArquivoIndisponivel):
        armazenamento.gravar_no_blob("analises.json", b"{}")

    assert blob.esperas == [] and len(blob.falhas) == 1


def test_a_rodada_seguinte_recupera_o_que_a_gravacao_final_perdeu(blob, pedidos):
    """Como a rodada de 21/12: as análises sobem em lotes e só a última gravação, com os envios, falha."""
    fila = tuple(montar_fila(pedidos))

    def so_o_primeiro_lote(nome):
        if nome == "analises.json" and "analises.json" in blob.arquivos:
            raise BlobUnknownError()

    blob.quebrar = so_o_primeiro_lote
    with pytest.raises(armazenamento.ArquivoIndisponivel):
        rodada.rodar(Modelo(fila), no_blob=True)
    salvas = guardadas(blob)
    assert 0 < len(salvas) < len(pedidos) and not any(g.get("envio") for g in salvas.values())

    blob.quebrar = lambda nome: None
    segundo = Modelo(fila)
    rodada.rodar(segundo, no_blob=True)

    assert sorted(segundo.atendidos) == sorted(set(e.pedido.order_id for e in fila) - set(salvas))
    assert all(g.get("envio") for g in guardadas(blob).values()) and len(guardadas(blob)) == len(pedidos)


@pytest.mark.parametrize("problema", ["fora do ar", "ilegivel"])
def test_sem_conseguir_ler_o_blob_nao_grava_por_cima(blob, pedidos, capsys, problema):
    blob.arquivos["analises.json"] = b"{"
    blob.fora_do_ar = problema == "fora do ar"

    assert rodada.main(["--blob"]) == 1

    assert blob.gravacoes == [] and blob.arquivos["analises.json"] == b"{"
    assert "A rodada falhou" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("erro", "codigo", "texto"),
    [
        (None, 0, "cota do dia acabou"),
        (LimiteAtingido(900), 0, "pediu 900 segundos"),
        (FalhaDoModelo(), 1, "FalhaDoModelo"),
    ],
)
def test_o_log_diz_por_que_parou_sem_citar_dado_de_pedido(blob, pedidos, monkeypatch, capsys, erro, codigo, texto):
    fila = tuple(montar_fila(pedidos))
    monkeypatch.setattr(rodada, "Roteador", lambda **_: Modelo(fila, ate=11, erro=erro))

    assert rodada.main(["--blob"]) == codigo

    saida = capsys.readouterr()
    assert texto in saida.out and "11 analisados" in saida.out
    for dado in (SECRETO, "extraviado", "Marca Teste", "Produto de teste"):
        assert dado not in saida.out + saida.err


def test_um_erro_inesperado_so_mostra_o_tipo(pedidos, monkeypatch, capsys):
    def quebrar():
        raise KeyError(SECRETO)

    monkeypatch.setattr(rodada, "carregar", quebrar)

    assert rodada.main([]) == 1
    saida = capsys.readouterr()
    assert "KeyError" in saida.out and SECRETO not in saida.out + saida.err


def test_sem_chave_nao_comeca(pedidos, monkeypatch, capsys, tmp_path):
    monkeypatch.delenv("GROQ_API_KEY")

    assert rodada.main([]) == 1
    assert "GROQ_API_KEY" in capsys.readouterr().out and not (tmp_path / "analises.json").exists()
