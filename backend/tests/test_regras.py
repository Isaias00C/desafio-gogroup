"""As regras do que o agente faz sozinho. Os registros são inventados."""

from dataclasses import replace
from datetime import date

import pytest
from fastapi.testclient import TestClient

from agente import instrucoes
from main import app, fila_com_ia, fila_da_ia, fila_da_regra, obter_investigacoes, obter_operacao
from repositories import regras_md
from services import casos, envio_automatico, liberacao, premissas, respostas, simulacao
from services import fila as modulo_fila
from services.casos import Caso
from services.operacao import Operacao
from services.pedidos import Cliente
from services.regras import Regras, carregar_regras, interpretar, ler_regras

client = TestClient(app)

REGRAS = Regras(
    limite_por_acao=60.0,
    teto_por_dia=5000.0,
    limite_reembolso=30.0,
    limite_valor_em_risco=150.0,
    excecoes_por_cliente=3,
    lotes_bloqueados=frozenset({("APC-1067", "L2607-B")}),
    impressora_com_falha="IMP-02",
)
SEM_REGRAS = Regras(problema="teste")
TABELA = """## Limites

Explicação.

| Nome | Valor | O que é |
| --- | --- | --- |
| limite_por_acao | R$ 60 | a |
| teto_por_dia | R$ 5.000 | b |
| limite_reembolso | R$ 30 | b |
| valor_em_risco_para_pessoa | R$ 150 | b |
| excecoes_por_cliente | 3 | c |
| lote_bloqueado | APC-1067 L2607-B | d |
| impressora_com_falha | IMP-02 | e |

## Outra seção

| limite_por_acao | R$ 9 | fora da seção, não vale |
"""


@pytest.fixture(autouse=True)
def limpar_cache():
    carregar_regras.cache_clear()
    yield
    carregar_regras.cache_clear()
    app.dependency_overrides.clear()
    obter_investigacoes.cache_clear()


@pytest.fixture
def novo(criar_pedido):
    """Pedido com um cliente próprio. Com o valor padrão, reenviar custa R$ 34 e recupera."""
    return lambda order_id, **campos: criar_pedido(**{"order_id": order_id, "customer_id": f"C-{order_id}", **campos})


def montar(*pedidos, regras=REGRAS):
    return {e.pedido.order_id: e for e in modulo_fila.montar_fila(pedidos, regras=regras)}


def usar(fila):
    fila = tuple(fila)
    app.dependency_overrides[obter_operacao] = lambda: Operacao(fila, {})
    app.dependency_overrides[fila_da_ia] = fila_da_regra  # sem a camada da IA
    app.dependency_overrides[fila_com_ia] = fila_da_regra
    obter_investigacoes.cache_clear()
    return fila


# O arquivo


def test_o_arquivo_do_projeto_e_valido_e_tem_os_valores_aprovados():
    assert ler_regras() == REGRAS


def test_le_so_a_tabela_da_secao_limites():
    assert interpretar(TABELA) == REGRAS


@pytest.mark.parametrize(
    ("velho", "novo_texto", "problema"),
    [
        ("R$ 60 |", "60 |", "limite_por_acao"),
        ("R$ 60 |", "R$ -60 |", "limite_por_acao"),
        ("R$ 5.000", "R$ 5000,5", "teto_por_dia"),
        ("R$ 5.000", "sem teto", "teto_por_dia"),
        ("| 3 |", "| 0 |", "excecoes_por_cliente"),
        ("| 3 |", "| três |", "excecoes_por_cliente"),
        ("APC-1067 L2607-B", "APC1067 L2607-B", "lote_bloqueado"),
        ("| IMP-02 |", "|  |", "impressora_com_falha"),
        ("| teto_por_dia |", "| teto_diario |", "teto_diario"),
        ("| teto_por_dia | R$ 5.000 | b |\n", "", "faltam: teto_por_dia"),
        ("| teto_por_dia |", "| limite_por_acao |", "duas vezes"),
        ("## Limites", "## Valores", "falta a seção"),
    ],
)
def test_valor_invalido_nao_libera_nada(tmp_path, caplog, velho, novo_texto, problema):
    arquivo = tmp_path / "regras.md"
    arquivo.write_text(TABELA.replace(velho, novo_texto, 1), encoding="utf-8")

    regras = ler_regras(arquivo)

    assert problema in regras.problema
    assert (regras.limite_por_acao, regras.teto_por_dia) == (0, 0)
    assert "nada que gaste dinheiro sai sozinho" in caplog.text


def test_sem_o_arquivo_nada_sai_e_o_health_avisa(monkeypatch, tmp_path, novo):
    monkeypatch.setattr(regras_md, "ARQUIVO", tmp_path / "nao-existe.md")
    carregar_regras.cache_clear()

    fila = usar(modulo_fila.montar_fila([novo("T1")]))
    saude = client.get("/api/health").json()

    assert not fila[0].liberado
    assert (fila[0].regra_pessoa, fila[0].tratar_hoje) == ("regras_indisponiveis", True)
    assert saude["regras"] == "invalidas" and "Nada é liberado" in saude["aviso"]
    resumo = client.get("/api/resumo").json()["automacao"]
    assert (resumo["regras_ok"], resumo["liberados"], resumo["gasto"]) == (False, 0, 0)
    codigos = [p["codigo"] for p in client.get("/api/premissas").json()["premissas"]]
    assert "regras_indisponiveis" in codigos and "limite_por_acao" not in codigos


def test_mudar_o_arquivo_muda_o_comportamento(monkeypatch, tmp_path, novo):
    arquivo = tmp_path / "regras.md"
    arquivo.write_text(TABELA.replace("R$ 60 |", "R$ 30 |"), encoding="utf-8")
    monkeypatch.setattr(regras_md, "ARQUIVO", arquivo)
    carregar_regras.cache_clear()

    [excecao] = modulo_fila.montar_fila([novo("T1")])

    assert excecao.regra_pessoa == "acima_do_limite"


# Quem sai sem aprovação


@pytest.mark.parametrize(
    ("campos", "regra"),
    [
        ({}, None),
        ({"tipo": "falha_personalizacao"}, None),
        ({"status": "aguardando_transportadora"}, None),
        ({"status": "em_analise"}, "em_analise"),
        ({"valor": 208.33, "frete": 10.0}, None),  # custo R$ 60,00
        ({"valor": 208.38, "frete": 10.0}, "acima_do_limite"),  # custo R$ 60,01
        ({"tipo": "vazamento_produto", "sku": "APC-1067", "lote": "L2607-B"}, "lote_bloqueado"),
        ({"tipo": "vazamento_produto", "sku": "APC-1067", "lote": "L2607-A"}, None),
        ({"tipo": "vazamento_produto", "sku": "OUTRO", "lote": "L2607-B"}, None),
        ({"tipo": "extravio", "sku": "APC-1067", "lote": "L2607-B"}, None),  # só o vazamento é bloqueado
    ],
)
def test_reenviar_e_refazer(novo, campos, regra):
    excecao = montar(novo("T1", **campos))["T1"]

    assert excecao.decisao.acao in ("reenviar", "refazer_personalizacao")
    assert (excecao.liberado, excecao.regra_pessoa) == (regra is None, regra)
    assert (excecao.dia_liberacao, excecao.tratar_hoje) == ((1, False) if regra is None else (None, True))


def test_reembolso_nunca_sai_sozinho(novo):
    # Um item de um pedido de muitos: reembolsar custa menos do que reenviar.
    excecao = montar(novo("T1", tipo="item_faltante", valor=100.0, qtd_itens=10))["T1"]

    assert excecao.decisao.acao == "reembolsar"
    assert (excecao.liberado, excecao.regra_pessoa) == (False, "reembolso")
    barata = modulo_fila.Opcao("reembolsar", 1.0, 100.0)
    assert liberacao.impedimento(excecao.pedido, barata, 1, REGRAS) == "reembolso"


def test_acao_que_nao_recupera_nao_sai_sozinha(novo):
    pedido = novo("T1")

    assert liberacao.impedimento(pedido, modulo_fila.Opcao("reenviar", 34.0, 0.0), 1, REGRAS) == "custa_mais"


@pytest.mark.parametrize("tipo", ["atraso_entrega", "rastreio_parado"])
def test_so_atraso_nao_e_prova(novo, tipo):
    excecao = montar(novo("T1", tipo=tipo, dias_atraso=15, valor=150.0, cliente=Cliente(1, 2000.0)))["T1"]

    assert excecao.decisao.acao == "reenviar"
    assert (excecao.liberado, excecao.regra_pessoa) == (False, "so_atraso")


@pytest.mark.parametrize(("quantas", "liberado"), [(2, True), (3, False)])
def test_cliente_com_tres_excecoes_abertas_vai_para_uma_pessoa(novo, quantas, liberado):
    pedidos = [novo(f"T{n}", customer_id="MESMO") for n in range(quantas)]

    fila = montar(*pedidos)

    assert [e.liberado for e in fila.values()] == [liberado] * quantas
    if not liberado:
        assert {e.regra_pessoa for e in fila.values()} == {"cliente_com_varias_excecoes"}


def test_alarme_falso_nao_conta_como_excecao_do_cliente_mas_pagamento_conta(novo):
    base = [novo("T1", customer_id="C"), novo("T2", customer_id="C")]
    alarme = novo("T3", customer_id="C", tipo="atraso_entrega", dias_atraso=0)
    pagamento = novo("T4", customer_id="C", tipo="pagamento_pendente")

    assert montar(*base, alarme)["T1"].liberado
    assert montar(*base, pagamento)["T1"].regra_pessoa == "cliente_com_varias_excecoes"


def test_impressora_com_falha_registra_e_nao_bloqueia(novo):
    fila = montar(
        novo("COM", tipo="falha_personalizacao", maquina="IMP-02"),
        novo("SEM", tipo="falha_personalizacao", maquina="IMP-03"),
        novo("CARA", tipo="falha_personalizacao", maquina="IMP-02", valor=900.0),
    )

    assert (fila["COM"].liberado, fila["COM"].outra_impressora) == (True, True)
    assert not fila["SEM"].outra_impressora
    assert fila["CARA"].outra_impressora and not fila["CARA"].liberado  # vale também para quem o time trata


# Teto do dia


def test_dias_do_teto_nao_deixam_o_menor_passar_na_frente():
    assert liberacao.dias_no_teto([60.0, 40.0], 100.0) == [1, 1]  # exatamente no teto
    assert liberacao.dias_no_teto([60.0, 40.01], 100.0) == [1, 2]
    assert liberacao.dias_no_teto([60.0, 50.0, 10.0], 100.0) == [1, 2, 2]  # o de 10 não volta para o dia 1
    assert liberacao.dias_no_teto([], 100.0) == []


def test_teto_libera_o_que_mais_recupera_e_o_resto_nao_vai_para_o_time(novo):
    regras = replace(REGRAS, teto_por_dia=100.0)  # cabem 2 reenvios de cerca de R$ 40 por dia
    ricos = Cliente(n_pedidos=1, receita_acumulada=2000.0)
    pedidos = [novo(f"T{n}", valor=100.0 + n, cliente=ricos) for n in range(5)]

    fila = montar(*pedidos, regras=regras)

    por_valor = sorted(fila.values(), key=lambda e: -e.valor_recuperavel)
    assert [e.dia_liberacao for e in por_valor] == [1, 1, 2, 2, 3]
    assert not any(e.tratar_hoje for e in fila.values())
    assert liberacao.dias_no_teto([e.custo_acao for e in por_valor], 100.0) == [1, 1, 2, 2, 3]


def test_acao_mais_cara_que_o_teto_vai_para_uma_pessoa(novo):
    excecao = montar(novo("T1"), regras=replace(REGRAS, teto_por_dia=30.0))["T1"]

    assert (excecao.liberado, excecao.regra_pessoa) == (False, "acima_do_limite")


def test_liberado_nao_ocupa_vaga_nem_reserva(novo, monkeypatch):
    monkeypatch.setattr(modulo_fila, "CAPACIDADE_DIA", 1)
    monkeypatch.setattr(modulo_fila, "RESERVA_ATRASO_VAGAS", 1)
    atrasado = novo("LIBERADO", dias_atraso=30)
    do_time = novo("TIME", valor=900.0)

    fila = montar(atrasado, do_time)

    assert (fila["LIBERADO"].liberado, fila["LIBERADO"].reserva_atraso) == (True, False)
    assert fila["TIME"].tratar_hoje
    # Sem automação, a ordem continua a mesma: o atraso longo usa a vaga reservada.
    primeiro = modulo_fila.ordem_sem_envio(fila.values())[0]
    assert (primeiro.pedido.order_id, primeiro.reserva_atraso) == ("LIBERADO", True)


def test_sem_automacao_nada_muda_com_as_regras(novo, monkeypatch):
    monkeypatch.setattr(modulo_fila, "CAPACIDADE_DIA", 2)
    monkeypatch.setattr(respostas, "CAPACIDADE_DIA", 2)
    pedidos = [novo(f"T{n}", valor=100.0 + 30 * n, dias_atraso=8 + n) for n in range(6)]
    com = modulo_fila.montar_fila(pedidos, regras=REGRAS)
    sem = modulo_fila.montar_fila(pedidos, regras=SEM_REGRAS)

    assert any(e.liberado for e in com)
    for medir in (modulo_fila.comparar_hoje, modulo_fila.testar_cenarios):
        antes, depois = medir(sem), medir(com)
        for a, d in zip([antes] if isinstance(antes, dict) else antes, [depois] if isinstance(depois, dict) else depois):
            assert (a["nossa_fila"], a["ordem_chegada"]) == (d["nossa_fila"], d["ordem_chegada"])
    assert respostas.resumo(com, REGRAS)["hoje"] == respostas.resumo(sem, SEM_REGRAS)["hoje"]
    campos = ("nossa_fila", "ordem_chegada")
    assert [[p[c] for c in campos] for p in modulo_fila.curva(com)] == [
        [p[c] for c in campos] for p in modulo_fila.curva(sem)
    ]


def test_comparacao_da_a_mesma_automacao_as_duas_ordens_e_so_o_que_coube_hoje(novo, monkeypatch):
    monkeypatch.setattr(modulo_fila, "CAPACIDADE_DIA", 1)
    monkeypatch.setattr(respostas, "CAPACIDADE_DIA", 1)
    regras = replace(REGRAS, teto_por_dia=40.0)  # um reenvio por dia
    pedidos = [novo("L1", valor=100.0), novo("L2", valor=90.0), novo("TIME", valor=900.0)]
    fila = modulo_fila.montar_fila(pedidos, regras=regras)
    valor = {e.pedido.order_id: e.valor_recuperavel for e in fila}

    chegada, nossa = respostas.impacto(fila)["comparacao"]
    curva = modulo_fila.curva(fila)

    hoje = round(valor["L1"] + valor["TIME"], 2)
    assert nossa["com_envio"] == chegada["com_envio"] == {"tratativas": 2, "recuperavel": hoje}
    assert [p["nossa_fila_com_envio"] for p in curva][:2] == [hoje, round(hoje + valor["L2"], 2)]
    assert respostas.resumo(fila, regras)["envio_automatico"]["gasto_hoje"] <= regras.teto_por_dia


# Quando tratar custa mais do que salva

SEM_VALOR = {"valor": 1.0, "cliente": Cliente(n_pedidos=1, receita_acumulada=1.0)}


@pytest.mark.parametrize(
    ("campos", "situacao"),
    [
        ({"tipo": "ruptura_pos_venda", "valor": 20.0}, "enviado"),
        ({"tipo": "endereco_divergente"}, "enviado"),
        ({"tipo": "rastreio_parado"}, "enviado"),  # cobrar não custa nada
        ({"tipo": "pagamento_pendente"}, "nao_enviado"),
        ({"tipo": "pagamento_pendente", "dias_atraso": 30}, "nao_enviado"),  # pagamento não entra na reserva
        ({"tipo": "atraso_entrega", "dias_atraso": 1, "data_entrega": date(2026, 9, 9)}, "nao_enviado"),
        ({"tipo": "endereco_divergente", "dias_atraso": 10}, "enviado"),
        ({"tipo": "endereco_divergente", "dias_atraso": 11}, "time"),
        ({"tipo": "ruptura_pos_venda", "valor": 20.0, "dias_atraso": 11}, "time"),
        ({"tipo": "endereco_divergente", "status": "aguardando_cliente"}, "esperando"),
    ],
)
def test_quando_tratar_custa_mais_do_que_salva(novo, campos, situacao):
    excecao = montar(novo("T1", **{**SEM_VALOR, **campos}))["T1"]

    assert excecao.valor_recuperavel <= 0
    assert (excecao.envio_automatico, excecao.vai_para_pessoa, excecao.nao_enviado) == (
        situacao == "enviado", situacao == "esperando", situacao == "nao_enviado",
    )
    assert excecao.tratar_hoje is (situacao == "time")
    if situacao == "time":
        assert (excecao.reserva_atraso, excecao.regra_pessoa) == (True, "atraso_longo_sem_valor")


def test_acima_de_10_dias_e_o_limite():
    assert envio_automatico.RESERVA_ATRASO_ACIMA_DE == 10


# Acompanhamento: a transportadora informa extravio


def extraviado(**campos):
    caso = Caso("T1", "transportadora", date(2026, 9, 29), False, vence=1, **campos)
    leitura = {"leitura": "extraviado", "passo": "escalar", "informacao": "", "confianca": "alta"}
    casos.aplicar_resposta(caso, "A carga foi extraviada.", leitura, 1)
    return caso


def test_extravio_que_passa_nas_regras_espera_o_teto_e_nao_pede_aprovacao():
    caso = extraviado(impedimento=None, custo_reenvio=40.0, valor_reenvio=10.0)

    assert (caso.estado, caso.proposta, caso.historico) == ("aguardando_teto", None, [])
    casos.reenviar(caso, 1)
    assert (caso.estado, caso.historico) == ("aguardando_entrega", [(1, "reenviar")])
    casos.confirmar_entrega(caso, True, 4)
    assert (caso.estado, caso.motivo_encerramento) == ("encerrado", "reenviado")


@pytest.mark.parametrize(
    ("campos", "regra"),
    [
        ({"impedimento": "acima_do_limite"}, "acima_do_limite"),
        ({"impedimento": "em_analise"}, "em_analise"),
        ({}, "regras_indisponiveis"),  # sem avaliação, pede aprovação
        ({"impedimento": None, "reenviado": True}, "segundo_reenvio"),
    ],
)
def test_extravio_que_nao_passa_pede_aprovacao(campos, regra):
    caso = extraviado(**campos)

    assert (caso.estado, caso.proposta, caso.regra_da_pessoa) == ("aguardando_aprovacao", "reenviar", regra)
    assert liberacao.MOTIVOS[regra] in caso.motivo_da_pessoa


@pytest.mark.parametrize(
    ("campos", "barrado"),
    [
        ({}, None),
        ({"status": "em_analise"}, "em_analise"),
        ({"valor": 900.0}, "acima_do_limite"),
    ],
)
def test_reenvio_avaliado_como_extravio(novo, campos, barrado):
    excecao = montar(novo("T1", tipo="rastreio_parado", **campos))["T1"]

    assert excecao.impedimento_reenvio == barrado
    assert excecao.reenvio.acao == "reenviar" and excecao.reenvio.valor_recuperavel != 0


def test_reenvios_do_acompanhamento_contam_no_teto_do_dia(novo, monkeypatch):
    regras = replace(REGRAS, teto_por_dia=100.0)
    # A transportadora responde a todos que a carga se perdeu.
    monkeypatch.setattr(simulacao, "escolher_resposta", lambda tipo, ponto: "extraviado")
    leituras = {"transportadora/extraviado": {
        "leitura": "extraviado", "passo": "escalar", "informacao": "", "confianca": "alta",
    }}
    ricos = Cliente(n_pedidos=1, receita_acumulada=2000.0)
    pedidos = [novo(f"C{n}", tipo="rastreio_parado", dias_atraso=3, cliente=ricos) for n in range(5)]
    pedidos += [novo("DA_FILA", cliente=ricos)]  # usa parte do teto de hoje
    fila = modulo_fila.montar_fila(pedidos, regras=regras)
    custo = {e.pedido.order_id: e.reenvio.custo for e in fila if e.reenvio}
    da_fila = next(e for e in fila if e.pedido.order_id == "DA_FILA")

    resultado = simulacao.simular(fila, leituras, teto=regras.teto_por_dia)

    dias = resultado["dias"]
    assert dias[0]["gasto_sem_aprovacao"] == da_fila.custo_acao
    assert all(d["gasto_sem_aprovacao"] <= regras.teto_por_dia for d in dias)
    assert [d["aguardando_teto"] for d in dias[1:4]] == [3, 1, 0]  # cabem 2 de R$ 34 por dia
    assert resultado["reenvios_sem_aprovacao"] == {"quantidade": 5, "gasto": round(sum(custo.values()), 2)}


def test_no_dia_cheio_pela_fila_o_reenvio_espera(novo, monkeypatch):
    regras = replace(REGRAS, teto_por_dia=40.0)
    monkeypatch.setattr(simulacao, "escolher_resposta", lambda tipo, ponto: "extraviado")
    leituras = {"transportadora/extraviado": {
        "leitura": "extraviado", "passo": "escalar", "informacao": "", "confianca": "alta",
    }}
    ricos = Cliente(n_pedidos=1, receita_acumulada=2000.0)
    pedidos = [novo(f"F{n}", cliente=ricos) for n in range(2)]  # enchem hoje e o dia útil seguinte
    pedidos.append(novo("CASO", tipo="rastreio_parado", dias_atraso=3, cliente=ricos))
    fila = modulo_fila.montar_fila(pedidos, regras=regras)

    dias = simulacao.simular(fila, leituras, teto=40.0)["dias"]

    assert [d["aguardando_teto"] for d in dias[:3]] == [0, 1, 0]
    assert [d["gasto_sem_aprovacao"] for d in dias[:3]] == [34.0, 34.0, 34.0]


# O que a API mostra


@pytest.fixture
def exemplo(novo):
    secreto = {"marca": "MARCASECRETA", "cidade": "CIDADESECRETA", "produto": "PRODUTOSECRETO"}
    return usar(modulo_fila.montar_fila([
        novo("L1", tipo="falha_personalizacao", maquina="IMP-02", customer_id="SEGREDO1", **secreto),
        novo("L2", customer_id="SEGREDO2", **secreto),
        novo("P1", valor=987.65, customer_id="SEGREDO3", **secreto),
        novo("P2", status="em_analise", customer_id="SEGREDO4", **secreto),
    ], regras=REGRAS))


def test_resumo_mostra_o_que_as_regras_fazem(exemplo):
    corpo = client.get("/api/resumo").json()["automacao"]
    liberadas = [e for e in exemplo if e.liberado]

    assert (corpo["regras_ok"], corpo["limite_por_acao"], corpo["teto_por_dia"]) == (True, 60.0, 5000.0)
    assert (corpo["liberados"], corpo["gasto"]) == (2, round(sum(e.custo_acao for e in liberadas), 2))
    assert [(d["dia"], d["data"], d["quantidade"]) for d in corpo["por_dia"]] == [(1, "2026-09-30", 2)]
    assert (corpo["precisam_de_pessoa_antes"], corpo["precisam_de_pessoa"]) == (4, 2)
    assert {r["codigo"]: r["quantidade"] for r in corpo["por_regra"]} == {"acima_do_limite": 1, "em_analise": 1}


def test_lista_dos_liberados_so_traz_codigo_e_decisao(exemplo):
    resposta = client.get("/api/liberados")
    corpo = resposta.json()

    assert (corpo["simulado"], corpo["total"]) == (True, 2)
    assert {i["order_id"]: i["outra_impressora"] for i in corpo["itens"]} == {"L1": True, "L2": False}
    campos = {"order_id", "dia", "data", "acao", "acao_rotulo", "outra_impressora", "execucao", "analise_ia"}
    assert all(set(i) == campos and i["execucao"] is None for i in corpo["itens"])
    assert corpo["executados_pela_ia"] == 0
    for segredo in ("SEGREDO", "SECRET", "IMP-02", "987"):
        assert segredo not in resposta.text
    assert not {"custo", "valor", "gasto"} & {chave for item in corpo["itens"] for chave in item}
    assert client.get("/api/liberados", params={"dia": 2}).json()["total"] == 0
    assert client.get("/api/liberados", params={"dia": 0}).status_code == 422
    assert len(client.get("/api/liberados", params={"por_pagina": 1}).json()["itens"]) == 1


def test_pendencias_dizem_por_qual_regra(exemplo):
    corpo = client.get("/api/pendencias").json()

    assert {i["order_id"]: i["regra"] for i in corpo["itens"]} == {"P1": "acima_do_limite", "P2": "em_analise"}
    assert all(liberacao.MOTIVOS[i["regra"]] in i["motivo"] for i in corpo["itens"])


def test_decisoes_separam_o_que_foi_liberado(exemplo):
    corpo = client.get("/api/decisoes").json()

    assert corpo["aprovacao"] == {"automatica": 0, "requer_aprovacao": 2, "liberada_pela_regra": 2}
    assert sum(d["sem_aprovacao"] for d in corpo["por_decisao"]) == 2


def test_premissas_listam_as_regras_com_os_valores_do_arquivo():
    lista = {p["codigo"]: p for p in premissas.listar(regras=REGRAS)}

    assert lista["limite_por_acao"]["valor"] == "R$ 60,00"
    assert lista["teto_por_dia"]["valor"] == "R$ 5.000,00"
    assert lista["excecoes_por_cliente"]["valor"].startswith("3 ou mais")
    assert "APC-1067 lote L2607-B" in lista["lote_bloqueado"]["valor"]
    assert "IMP-02" in lista["impressora_com_falha"]["valor"]
    assert all(p["justificativa"] and p["fonte"] == "nossa" for c, p in lista.items() if c in {"reembolso", "um_reenvio"})


def test_agente_investigador_recebe_as_regras_sem_a_analise():
    assert "## Limites" in instrucoes.INSTRUCOES
    assert "não por você" in instrucoes.INSTRUCOES
    assert instrucoes.FIM_DAS_REGRAS not in instrucoes.INSTRUCOES
    assert instrucoes.VERSAO >= 6


# Quem espera resposta não ocupa vaga e só volta se precisar de uma pessoa

RICO = Cliente(n_pedidos=1, receita_acumulada=2000.0)


def test_quem_espera_resposta_nao_ocupa_vaga(novo, monkeypatch):
    monkeypatch.setattr(modulo_fila, "CAPACIDADE_DIA", 1)
    esperando = novo("ESPERA", tipo="endereco_divergente", status="aguardando_cliente", dias_atraso=30,
                     valor=3000.0, cliente=RICO)
    do_time = novo("TIME", valor=900.0)

    fila = montar(esperando, do_time)

    assert (fila["ESPERA"].tratar_hoje, fila["ESPERA"].reserva_atraso, fila["ESPERA"].ocupa_vaga) == (False,) * 3
    assert fila["TIME"].tratar_hoje
    assert [e.pedido.order_id for e in modulo_fila.precisam_de_pessoa(fila.values())] == ["TIME"]
    # Sem automação, a ordem não muda: o atraso longo continua usando a vaga reservada.
    assert modulo_fila.ordem_sem_envio(fila.values())[0].pedido.order_id == "ESPERA"


def test_o_dia_do_time_segue_a_mesma_ordem_da_fila(novo, monkeypatch):
    monkeypatch.setattr(modulo_fila, "CAPACIDADE_DIA", 3)
    monkeypatch.setattr(modulo_fila, "RESERVA_ATRASO_VAGAS", 1)
    pedidos = [novo(f"V{n}", valor=900.0 - n) for n in range(4)]
    pedidos += [novo(f"A{n}", valor=300.0, dias_atraso=20 - n) for n in range(2)]
    fila = modulo_fila.montar_fila(pedidos, regras=REGRAS)
    espera = modulo_fila.precisam_de_pessoa(fila)

    tratados, restam = modulo_fila.atender_um_dia(list(reversed(espera)))

    assert [e.pedido.order_id for e in tratados] == ["A0", "V0", "V1"]  # reserva e depois o maior valor
    assert [e.pedido.order_id for e in tratados] == [e.pedido.order_id for e in fila if e.tratar_hoje]
    segundo, sobra = modulo_fila.atender_um_dia(restam)
    assert [e.pedido.order_id for e in segundo] == ["A1", "V2", "V3"] and not sobra


@pytest.fixture
def com_retorno(novo, monkeypatch):
    """Time de uma tratativa por dia e uma transportadora que nunca responde."""
    monkeypatch.setattr(modulo_fila, "CAPACIDADE_DIA", 1)
    monkeypatch.setattr(simulacao, "escolher_resposta", lambda tipo, ponto: simulacao.SILENCIO)
    pedidos = [novo(f"T{n}", valor=900.0 - n) for n in range(3)]  # reenvios caros: ficam com o time
    pedidos += [novo(f"C{n}", tipo="rastreio_parado", dias_atraso=3, cliente=RICO) for n in range(2)]
    return tuple(modulo_fila.montar_fila(pedidos, regras=REGRAS))


def test_quem_passa_a_precisar_de_pessoa_volta_para_a_fila_uma_vez(com_retorno):
    dias = simulacao.simular(com_retorno, {}, teto=5000.0)["dias"]
    campos = ("voltaram_para_fila", "fila_do_time", "tratados_pelo_time", "restam_na_fila")

    # Os dois casos insistem no dia 1 e, sem resposta, voltam no dia 2.
    assert [tuple(d[c] for c in campos) for d in dias[:6]] == [
        (0, 3, 1, 2), (0, 2, 1, 1), (2, 3, 1, 2), (0, 2, 1, 1), (0, 1, 1, 0), (0, 0, 0, 0),
    ]
    # Depois o atraso passa de 10 dias úteis, mas quem já voltou não volta de novo.
    assert sum(d["voltaram_para_fila"] for d in dias) == dias[-1]["com_pessoa"] + dias[-1]["aguardando_aprovacao"] == 2


def test_hoje_nao_depende_da_simulacao(com_retorno, monkeypatch):
    sem_resposta = simulacao.simular(com_retorno, {}, teto=5000.0)["dias"][0]
    monkeypatch.setattr(simulacao, "escolher_resposta", lambda tipo, ponto: "extraviado")

    assert simulacao.simular(com_retorno, {}, teto=5000.0)["dias"][0] == sem_resposta
    assert sem_resposta["fila_do_time"] == len(modulo_fila.precisam_de_pessoa(com_retorno))


def test_os_dias_de_fila_sao_um_numero_so_em_todas_as_telas(com_retorno):
    usar(com_retorno)

    resumo = client.get("/api/resumo").json()
    briefing = client.get("/api/briefing").json()["numeros"]
    pendencias = client.get("/api/pendencias").json()

    dias = resumo["automacao"]["dias_de_trabalho"]
    assert resumo["envio_automatico"]["dias_de_fila"] == briefing["risco"]["dias_de_fila"] == dias
    assert "com_o_agente_hoje" not in briefing["feito"]
    assert pendencias["total"] == briefing["fazer"]["hoje"]


def test_premissas_de_quem_espera_e_de_quem_volta():
    lista = {p["codigo"]: p for p in premissas.listar(regras=REGRAS)}

    assert "sem mandar outra mensagem" in lista["envio_para_pessoa"]["valor"]
    assert "Volta para a fila" in lista["volta_para_fila"]["valor"]
    assert lista["volta_para_fila"]["fonte"] == "nossa"
