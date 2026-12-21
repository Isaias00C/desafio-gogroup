"""A política que a IA escreve por grupo: aplicação, travas, conferência, placar e rota. Registros inventados e modelo falso."""

import copy
import json

import pytest
from fastapi.testclient import TestClient

from agente import politica as agente_politica
from agente.analise import fatos
from main import app, obter_analises, obter_operacao
from repositories.politica_json import ArquivoDaPolitica
from scripts import escrever_politica as script
from scripts import rodada
from services import analises, placar, politica
from services.analises import Analises, montar_contexto
from services.analises_na_tela import AnalisesNaTela
from services.corrida import correr
from services.fila import montar_fila
from services.operacao import Operacao
from services.pedidos import Rota
from services.regras import carregar_regras

CAUSAS = [
    {"tipo": "avaria_transporte", "filtros": {"transportadora": "Carga Norte"}, "explicacao": "Quebra no caminho."},
    {"tipo": "falha_personalizacao", "filtros": {"maquina": "IMP-02"}, "explicacao": "A impressora falha."},
]
ROTAS = {("Carga Norte", "SP"): Rota(3, 10.0), ("Boa Entrega", "SP"): Rota(3, 14.0), ("Cara Demais", "SP"): Rota(3, 30.0)}
COM_CAUSA = "avaria_transporte|entregue|transportadora=Carga Norte"
SEM_CAUSA = "avaria_transporte|entregue|sem_causa"
REENVIO = {
    "assunto": "Reenvio do pedido {pedido}",
    "texto": "Envie de novo {produto} do pedido {pedido} pela {substituta}, não pela {transportadora}. "
    "Responda confirmando quando sair.\n\nEquipe de Operações",
}
REEMBOLSO = {
    "assunto": "Pedido {pedido}",
    "texto": "Olá,\n\nPedimos desculpas pelo problema no pedido {pedido}. O valor será reembolsado.\n\nEquipe {marca}",
}


def diretriz(**campos):
    return {
        "acao": "reenviar", "reembolsar_ate": 0, "cuidados": ["outra_transportadora"], "quem": "agente",
        "confianca": "alta", "complexidade": "simples", "motivo": "A avaria vem do transporte, então ele precisa mudar.",
        "mensagens": {"reenviar": REENVIO, "reembolsar": REEMBOLSO}, **campos,
    }


def escrita(**diretrizes):
    """Uma política pronta. As chaves são `com_causa` e `sem_causa`."""
    base = agente_politica.nova_base(CAUSAS, ROTAS)
    codigos = {"com_causa": COM_CAUSA, "sem_causa": SEM_CAUSA}
    return {
        **base, "diretrizes": {codigos[nome]: d for nome, d in diretrizes.items()}, "provedor": "groq", "modelo": "m",
        "tokens": {"entrada": 1000, "saida": 1000}, "custo_usd": 0.0, "simulacoes": 2, "feito_em": "2026-12-21T10:00:00Z",
    }


@pytest.fixture
def pedidos(criar_pedido):
    def avaria(order_id, transportadora, valor=100.0):
        return criar_pedido(
            order_id=order_id, customer_id=f"SEGREDO{order_id}", tipo="avaria_transporte", transportadora=transportadora,
            valor=valor, data_entrega=criar_pedido().prometida_correta,
        )

    return [avaria("A1", "Carga Norte"), avaria("A2", "Carga Norte", 900.0), avaria("B1", "Boa Entrega")]


@pytest.fixture
def fila(pedidos):
    return tuple(montar_fila(pedidos))


def avaliar(fila, escrita_):
    contexto = montar_contexto(fila, carregar_regras(), politica=escrita_)
    return {e.pedido.order_id: (e, final) for e, final in Analises().avaliar(fila, contexto)}


def test_a_diretriz_decide_o_grupo_inteiro_e_o_que_ficou_sem_ela_aguarda(fila):
    decididos = avaliar(fila, escrita(com_causa=diretriz()))

    assert set(decididos) == {"A1", "A2"}  # B1 não tem diretriz, e a regra não entra no lugar
    e, final = decididos["A1"]
    assert (final["origem"], final["acao"], final["cuidados"]) == ("politica", "reenviar", ["outra_transportadora"])
    assert final["resultado"] == "executado"
    assert "pela Boa Entrega, não pela Carga Norte" in final["mensagem"]["texto"] and "A1" in final["mensagem"]["assunto"]
    assert "{" not in final["mensagem"]["assunto"] + final["mensagem"]["texto"]


def test_o_custo_e_o_do_frete_da_transportadora_nova_e_as_travas_continuam(fila):
    decididos = avaliar(fila, escrita(com_causa=diretriz()))

    antes = {e.pedido.order_id: e for e in fila}["A1"]
    assert decididos["A1"][1]["custo_acao"] == pytest.approx(antes.custo_acao + 4.0)  # 14,00 no lugar de 10,00
    caro = decididos["A2"][1]
    assert caro["resultado"] == "barrado" and {"risco_alto", "acima_do_limite"} <= {t["codigo"] for t in caro["travas"]}


def test_a_ia_pode_reembolsar_os_baratos_e_mandar_o_grupo_para_uma_pessoa(fila):
    ate_100 = avaliar(fila, escrita(com_causa=diretriz(reembolsar_ate=100)))
    assert (ate_100["A1"][1]["acao"], ate_100["A2"][1]["acao"]) == ("reembolsar", "reenviar")
    assert ate_100["A1"][1]["mensagem"]["destinatario"] == "cliente" and ate_100["A1"][1]["cuidados"] == []

    para_pessoa = avaliar(fila, escrita(com_causa=diretriz(quem="pessoa")))["A1"][1]
    assert para_pessoa["resultado"] == "barrado" and [t["codigo"] for t in para_pessoa["travas"]] == ["ia_passou"]


def test_o_que_a_politica_mandou_nao_sai_de_novo_quando_ela_muda(fila, monkeypatch):
    monkeypatch.setattr(analises, "hoje_em_brasilia", lambda: "2026-12-21")
    primeira = montar_contexto(fila, carregar_regras(), politica=escrita(com_causa=diretriz()))
    Analises().fechar(fila, primeira, registrar_envios=True)
    guardadas = Analises().guardadas()
    assert set(guardadas) == {"A1"} and guardadas["A1"]["envio"]["modo"] == "simulado"  # A2 foi barrado: não se guarda

    outra = avaliar(fila, escrita(com_causa=diretriz(acao="reembolsar", cuidados=[])))
    assert outra["A1"][1]["acao"] == "reenviar" and outra["A1"][1]["envio"]["acao"] == "reenviar"
    assert outra["A2"][1]["acao"] == "reembolsar"


def test_uma_analise_individual_reprovada_segue_a_politica(fila):
    contexto = montar_contexto(fila, carregar_regras())
    ruim = lambda *_: {"choices": [{"message": {"tool_calls": []}}], "usage": {}}  # noqa: E731
    e = next(e for e in fila if e.pedido.order_id == "A1")
    assert Analises().analisar(e, contexto, ruim)["reprovada"]

    assert avaliar(fila, None)["A1"][1]["resultado"] == "barrado"
    final = avaliar(fila, escrita(com_causa=diretriz()))["A1"][1]
    assert (final["origem"], final["resultado"]) == ("politica", "executado")


def test_reescrever_um_tipo_mantem_as_outras_diretrizes(pedidos, criar_pedido, monkeypatch):
    todos = [*pedidos, criar_pedido(order_id="X1", customer_id="X1", tipo="extravio", transportadora="Carga Norte")]
    monkeypatch.setattr(script, "carregar", lambda: (todos, ROTAS))
    monkeypatch.setattr(script.ArquivoDePadroes, "ultima", lambda _: {"padroes": CAUSAS})
    extravio = next(c for c in politica.agrupar(montar_fila(todos), CAUSAS) if c.startswith("extravio"))
    antiga = escrita(com_causa=diretriz(), sem_causa=diretriz(cuidados=[]))
    antiga["diretrizes"][extravio] = diretriz(motivo="Antiga.")
    ArquivoDaPolitica(agente_politica.VERSAO).registrar({**antiga, "sem_diretriz": [], "recusas": 0, "assinatura": "x"})

    nova = script.escrever(Modelo(("registrar_politica", [proposta("g1")])), False, so_tipos=["extravio"])

    assert nova["diretrizes"][COM_CAUSA] == antiga["diretrizes"][COM_CAUSA]
    assert nova["diretrizes"][extravio]["motivo"] != "Antiga." and nova["simulacoes"] == 2
    assert nova["tokens"]["entrada"] >= 1000  # o gasto das que ficaram continua na conta
    assert script.escrever(Modelo(), False) is None  # nada mudou: não chama o modelo


def test_o_email_a_transportadora_nao_saude_quem_assina(criar_pedido):
    fila = montar_fila([criar_pedido(order_id="R1", tipo="rastreio_parado", dias_atraso=3)])
    [(_, casos)] = politica.agrupar(fila, CAUSAS).items()
    texto = "Olá, equipe de Operações. Pedimos a localização do pedido {pedido} e a previsão de entrega.\n\nEquipe de Operações"
    d = diretriz(acao="cobrar_transportadora", cuidados=[], mensagens={"cobrar_transportadora": {"assunto": "Pedido {pedido}", "texto": texto}})

    assert "é quem assina" in " ".join(politica.conferir(d, casos, escrita(), fatos))


def test_modelo_fora_do_ar_nao_apaga_a_politica(pedidos, monkeypatch):
    monkeypatch.setattr(script, "carregar", lambda: (pedidos, ROTAS))
    monkeypatch.setattr(script.ArquivoDePadroes, "ultima", lambda _: {"padroes": CAUSAS})
    antiga = escrita(com_causa=diretriz(), sem_causa=diretriz(cuidados=[], motivo="Rende 5 reais."))
    ArquivoDaPolitica(agente_politica.VERSAO).registrar({**antiga, "sem_diretriz": [], "recusas": 0, "assinatura": "x"})

    nova = script.escrever(Modelo(), False)

    # A que ainda serve fica; a que não passa na conferência não volta.
    assert (list(nova["diretrizes"]), nova["mantidas"], nova["sem_diretriz"]) == ([COM_CAUSA], [COM_CAUSA], [SEM_CAUSA])


@pytest.mark.parametrize(("campos", "trecho"), [
    ({"acao": "cobrar_transportadora"}, "acao precisa ser uma destas"),
    ({"cuidados": ["outra_impressora"]}, "não se aplica"),
    ({"cuidados": ["inventado"]}, "não existe"),
    ({"reembolsar_ate": -1}, "valor em reais"),
    ({"quem": "robô"}, "agente ou pessoa"),
    ({"motivo": "Recupera 300 reais."}, "não escreva números"),
    ({"mensagens": {}}, "falta o e-mail"),
    ({"mensagens": {"reenviar": {**REENVIO, "texto": "Envie de novo o pedido {pedido} e confirme."}}}, "{substituta}"),
    ({"mensagens": {"reenviar": {**REENVIO, "texto": REENVIO["texto"] + " {cpf}"}}}, "cpf não existem"),
    ({"mensagens": {"reenviar": {**REENVIO, "texto": REENVIO["texto"] + " Sai em 7 dias."}}}, "não serve em 2 dos 2"),
])
def test_a_diretriz_que_nao_serve_volta_com_o_motivo(fila, campos, trecho):
    casos = politica.agrupar(fila, CAUSAS)[COM_CAUSA]

    assert not politica.conferir(diretriz(), casos, escrita(), fatos)
    assert trecho in " ".join(politica.conferir(diretriz(**campos), casos, escrita(), fatos))


# O agente

class Modelo:
    def __init__(self, *respostas):
        self.respostas, self.textos, self.escolhas = list(respostas), [], []

    def __call__(self, mensagens, ferramentas, escolha, tempo_limite):
        self.textos.append(mensagens[-1]["content"])
        self.escolhas.append(escolha)
        nome, propostas = self.respostas.pop(0)
        chamada = {"id": "c", "type": "function", "function": {
            "name": nome, "arguments": json.dumps({"diretrizes": propostas}),
        }}
        return {"choices": [{"message": {"tool_calls": [chamada]}}], "usage": {}}


def proposta(grupo, **campos):
    d = diretriz(**campos)
    emails = [{"acao": acao, **m} for acao, m in d.pop("mensagens").items()]
    return {"grupo": grupo, **d, "emails": emails}


def grupos_de(fila):
    return agente_politica.por_tipo(fila, CAUSAS)["avaria_transporte"]


def test_o_que_o_modelo_le_nao_traz_pedido_cliente_nem_a_escolha_da_regra(fila, pedidos):
    texto = agente_politica.abertura("avaria_transporte", grupos_de(fila), escrita())

    assert "SEGREDO" not in texto and not any(p.order_id in texto.split() for p in pedidos)
    assert "Quebra no caminho" in texto and "regra" not in texto.lower()
    # O alerta escrito à mão diz o que fazer com a Carga Norte: a IA precisa chegar lá sozinha.
    assert "reforce a embalagem" not in texto and "Se for reenviar" not in texto


def test_a_ia_simula_e_cada_grupo_e_aceito_por_si(fila):
    grupos = grupos_de(fila)
    com, sem = [f"g{list(grupos).index(c) + 1}" for c in (COM_CAUSA, SEM_CAUSA)]
    sem_cuidado = {"cuidados": [], "mensagens": {"reenviar": {**REENVIO, "texto": "Envie de novo o pedido {pedido} e confirme quando sair."}}}
    modelo = Modelo(
        ("simular_politica", [proposta(com)]),
        ("registrar_politica", [proposta(com), proposta(sem, **{**sem_cuidado, "motivo": "Rende 5 reais."})]),
        ("registrar_politica", [proposta(sem, **sem_cuidado)]),
    )

    aceitas, como_foi = agente_politica.escrever("avaria_transporte", grupos, escrita(), modelo)

    assert set(aceitas) == set(grupos) and como_foi["simulacoes"] == 1 and len(como_foi["recusas"]) == 1
    assert modelo.escolhas[0] == agente_politica.SIMULAR
    assert "outra_transportadora ->" in modelo.textos[1] and f"não mande de novo: {com}" in modelo.textos[2]


def test_a_ia_e_questionada_uma_vez_quando_registra_pior_do_que_testou(fila):
    grupos = {COM_CAUSA: grupos_de(fila)[COM_CAUSA]}
    pior = proposta("g1", acao="reembolsar", cuidados=[])
    modelo = Modelo(("simular_politica", [proposta("g1")]), ("registrar_politica", [pior]), ("registrar_politica", [pior]))

    aceitas, como_foi = agente_politica.escrever("avaria_transporte", grupos, escrita(), modelo)

    assert "recupera mais em todas as chances" in modelo.textos[2]
    assert aceitas[COM_CAUSA]["acao"] == "reembolsar" and como_foi["questionados"] == 1  # insistiu: a decisão é dela


def test_o_grupo_que_nao_passa_na_conferencia_fica_sem_diretriz(fila):
    ruim = proposta("g1", motivo="Rende 5 reais.")
    modelo = Modelo(*[("registrar_politica", [ruim])] * agente_politica.MAXIMO_DE_CHAMADAS)

    aceitas, como_foi = agente_politica.escrever("avaria_transporte", {COM_CAUSA: grupos_de(fila)[COM_CAUSA]}, escrita(), modelo)

    assert aceitas == {} and como_foi["sem_diretriz"] == [COM_CAUSA]


# O placar

def test_sem_repeticao_a_regra_vale_o_mesmo_de_sempre_e_o_cuidado_so_ganha_com_ela(fila):
    medida = placar.comparar(fila, escrita(com_causa=diretriz(), sem_causa=diretriz(cuidados=[])))
    zero, *outras = medida["faixas"]

    assert zero["chance"] == 0 and zero["regra"] == pytest.approx(sum(e.valor_recuperavel for e in fila), abs=0.03)
    assert zero["ia"] < zero["regra"]  # o frete da transportadora nova é maior
    assert len({f["ia"] for f in medida["faixas"]}) == 1  # nada na política repete o erro
    assert all(a["regra"] > b["regra"] for a, b in zip([zero, *outras], outras, strict=False))
    assert medida["sujeitos_a_repetir"] == {"regra": 2, "regra_com_cuidados": 2, "ia": 0}
    virada = medida["ganha_a_partir_de"]["regra"]
    assert 0 < virada < 1
    assert virada == pytest.approx((zero["regra"] - zero["ia"]) / ((zero["regra"] - outras[0]["regra"]) / 0.10), abs=0.01)


def test_o_placar_pune_a_causa_que_a_ia_deixou_passar(fila):
    distraida = placar.comparar(fila, escrita(com_causa=diretriz(cuidados=[]), sem_causa=diretriz(cuidados=[])))

    assert distraida["sujeitos_a_repetir"]["ia"] == 2
    assert distraida["faixas"][-1]["ia"] == distraida["faixas"][-1]["regra"]


def test_sem_politica_a_ia_nao_pontua(fila):
    medida = placar.comparar(fila, None)
    assert medida["cobertos"] == 0 and {f["ia"] for f in medida["faixas"]} == {0.0}


# O site

@pytest.fixture
def site(fila):
    app.dependency_overrides[obter_operacao] = lambda: Operacao(fila, ROTAS)
    obter_analises.cache_clear()
    yield TestClient(app)
    app.dependency_overrides.clear()
    obter_analises.cache_clear()


def test_o_site_segue_a_politica_e_a_rota_so_mostra_totais(site):
    assert site.get("/api/politica").json() == {"politica": None, "grupos": [], "placar": None}
    ArquivoDaPolitica(agente_politica.VERSAO).registrar(escrita(com_causa=diretriz()))
    obter_analises.cache_clear()

    assert site.get("/api/analises").json()["contagem"] == {
        "analisados": 2, "passou": 1, "precisa_de_voce": 1, "pela_politica": 2,
    }
    corpo = site.get("/api/politica").json()
    com_causa, sem_causa = corpo["grupos"]
    assert com_causa["diretriz"]["cuidados"] == ["Enviar por outra transportadora"]
    assert (com_causa["resolvidos"], com_causa["para_pessoa"], sem_causa["diretriz"]) == (1, 1, None)
    assert "SEGREDO" not in json.dumps(corpo) and '"A1"' not in json.dumps(corpo)
    pendentes = {i["order_id"]: i["regra"] for i in site.get("/api/pendencias").json()["itens"]}
    assert pendentes == {"A2": "risco_alto", "B1": "aguardando_ia"}
    detalhe = site.get("/api/pendencias/A2").json()["analise_ia"]
    assert detalhe["origem"] == "politica" and detalhe["cuidados"] == ["Enviar por outra transportadora"]


def test_a_corrida_conta_so_o_que_a_ia_decidiu(fila):
    regras, leitor = carregar_regras(), AnalisesNaTela()
    sem_politica = correr(leitor.aplicar(fila, regras))
    ArquivoDaPolitica(agente_politica.VERSAO).registrar(escrita(com_causa=diretriz()))
    com_politica = correr(leitor.aplicar(fila, regras), leitor.custo_por_caso())

    assert (sem_politica["do_agente"], sem_politica["do_time"]) == (0, 3)  # nada de projeção pela regra
    assert (com_politica["do_agente"], com_politica["do_time"], com_politica["analisados"]) == (1, 2, 2)
    assert com_politica["lados"]["agente"]["custo_ia_usd"] > 0


def test_a_rodada_so_olha_um_a_um_a_lista_de_hoje_e_o_que_ficou_sem_diretriz(fila):
    ArquivoDaPolitica(agente_politica.VERSAO).registrar(escrita(com_causa=diretriz()))
    contexto = montar_contexto(fila, carregar_regras(), politica=escrita(com_causa=diretriz()))

    assert {e.pedido.order_id for e in rodada.escolher(fila, contexto, Analises())} == {"A2", "B1"}  # A1 já saiu


def test_a_politica_de_outra_versao_nao_vale(fila):
    antiga = copy.deepcopy(escrita(com_causa=diretriz()))
    ArquivoDaPolitica(agente_politica.VERSAO + 1).registrar(antiga)

    assert AnalisesNaTela().ler(fila, carregar_regras()) == {}
