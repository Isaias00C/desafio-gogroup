"""O plano do dia que a IA monta: ela reparte as vagas, o código garante o mínimo. Registros inventados e modelo falso."""

import json

import pytest

from agente import plano as agente_plano
from agente.laco import RespostaInvalida
from scripts import planejar_dia
from services import plano
from services.fila import atender_um_dia, dependem_de_pessoa, montar_fila, precisam_de_pessoa
from services.fila_da_ia import aplicar
from services.premissas import CAPACIDADE_DIA, RESERVA_ATRASO_VAGAS
from services.regras import Regras

LIVRES = CAPACIDADE_DIA - RESERVA_ATRASO_VAGAS


def resposta(nome, argumentos):
    chamada = {"id": "c1", "type": "function", "function": {"name": nome, "arguments": json.dumps(argumentos)}}
    return {"choices": [{"message": {"tool_calls": [chamada]}}], "usage": {"total_tokens": 1}}


def frentes(extravio, divergente, motivo=None):
    lista = [{"grupo": "endereco_divergente", "vagas": divergente}, {"grupo": "extravio", "vagas": extravio}]
    return [{**f, "motivo": motivo} for f in lista if f["vagas"]] if motivo else [f for f in lista if f["vagas"]]


def registrar(extravio, divergente, resumo="Endereços primeiro, porque liberam rápido.", motivo="Resolve rápido."):
    return resposta("registrar_plano", {"frentes": frentes(extravio, divergente, motivo), "resumo": resumo})


class Modelo:
    def __init__(self, *respostas):
        self.respostas, self.textos, self.escolhas = list(respostas), [], []

    def __call__(self, mensagens, ferramentas, escolha, tempo_limite):
        self.textos.append(mensagens[-1]["content"])
        self.escolhas.append(escolha)
        return self.respostas.pop(0)


@pytest.fixture
def pedidos(criar_pedido):
    """40 atrasos longos de pouco valor, 150 extravios caros e 150 endereços um pouco mais baratos."""
    longos = [criar_pedido(order_id=f"L{n}", customer_id=f"SEGREDOL{n}", valor=20.0, dias_atraso=20 + n) for n in range(40)]
    caros = [criar_pedido(order_id=f"E{n}", customer_id=f"SEGREDOE{n}", valor=300.0 + n) for n in range(150)]
    outros = [
        criar_pedido(order_id=f"D{n}", customer_id=f"SEGREDOD{n}", tipo="endereco_divergente", valor=290.0 + n)
        for n in range(150)
    ]
    return [*longos, *caros, *outros]


@pytest.fixture
def fila(pedidos, sem_liberacao):
    return tuple(aplicar(montar_fila(pedidos), {}, Regras()))


def do_dia(fila):
    return [e.pedido.order_id for e in dependem_de_pessoa(fila)]


def test_o_plano_muda_o_dia_e_a_reserva_continua_na_frente(fila):
    com_plano = plano.aplicar(fila, frentes(20, LIVRES - 20))
    hoje = dependem_de_pessoa(com_plano)

    assert len(hoje) == CAPACIDADE_DIA and [e.posicao for e in com_plano[:3]] == [1, 2, 3]
    assert all(e.reserva_atraso for e in hoje[:RESERVA_ATRASO_VAGAS])
    assert [e.pedido.tipo for e in hoje[RESERVA_ATRASO_VAGAS:]] == ["endereco_divergente"] * (LIVRES - 20) + ["extravio"] * 20
    assert {e.pedido.order_id for e in com_plano} == {e.pedido.order_id for e in fila}  # ninguém some


def test_a_ordem_padrao_e_o_lugar_sem_o_plano_nao_mudam(fila):
    com_plano = plano.aplicar(fila, frentes(20, LIVRES - 20))

    por_id = {e.pedido.order_id: e for e in fila}
    assert all(e.ordem_valor == por_id[e.pedido.order_id].ordem_valor for e in com_plano)
    assert all(e.lugar_sem_envio == por_id[e.pedido.order_id].lugar_sem_envio for e in com_plano)
    assert do_dia(plano.aplicar(com_plano, ())) == do_dia(fila)  # sem frentes, volta a ser como antes


def test_a_simulacao_do_primeiro_dia_trata_a_mesma_lista(fila):
    com_plano = plano.aplicar(fila, frentes(20, LIVRES - 20))

    primeiro, _ = atender_um_dia(precisam_de_pessoa(com_plano))

    assert sorted(e.pedido.order_id for e in primeiro) == sorted(do_dia(com_plano))


@pytest.mark.parametrize(("lista", "trecho"), [
    ([], "ao menos um grupo"),
    ([{"grupo": "inventado", "vagas": 5}], "não está na lista"),
    ([{"grupo": ["extravio"], "vagas": 5}], "não está na lista"),
    ([{"grupo": "extravio", "vagas": 60}, {"grupo": "extravio", "vagas": 60}], "duas vezes"),
    ([{"grupo": "extravio", "vagas": 0}], "inteiro de 1 a"),
    ([{"grupo": "extravio", "vagas": 100}], f"precisam somar {LIVRES}"),
])
def test_a_distribuicao_que_nao_cabe_volta_com_o_motivo(fila, lista, trecho):
    assert trecho in " ".join(plano.conferir_vagas(fila, lista))


def test_o_plano_que_recupera_pouco_e_recusado_e_nao_vale_na_fila(fila, monkeypatch):
    ruim = frentes(0, LIVRES, "Resolve rápido.")
    monkeypatch.setattr(plano, "PISO_DO_PLANO", 1.01)  # acima do possível

    assert "recupera menos de" in " ".join(plano.conferir(fila, ruim, "Só endereços."))
    assert do_dia(aplicar(fila, {}, Regras(), {"frentes": ruim})) == do_dia(aplicar(fila, {}, Regras()))


def test_o_que_o_modelo_le_nao_traz_pedido_nem_cliente(fila, pedidos):
    texto = agente_plano.abertura(fila)

    assert f"Vagas livres para o seu plano: {LIVRES}" in texto and "endereco_divergente" in texto
    assert "SEGREDO" not in texto and not any(p.order_id in texto.split() for p in pedidos)


def test_a_ia_simula_ajusta_e_registra(fila):
    modelo = Modelo(
        resposta("simular_plano", {"frentes": frentes(LIVRES, 0)}),
        resposta("simular_plano", {"frentes": frentes(40, 40)}),  # não soma as vagas
        resposta("simular_plano", {"frentes": frentes(LIVRES - 30, 30)}),
        registrar(LIVRES - 30, 30),
    )

    feito = agente_plano.montar(fila, modelo)

    assert modelo.escolhas[0] == agente_plano.SIMULAR and modelo.escolhas[1] == "required"
    assert "Ordem padrão:" in modelo.textos[1] and "precisam somar" in modelo.textos[2]
    assert feito["simulacoes"] == 2 and [f["vagas"] for f in feito["frentes"]] == [30, LIVRES - 30]


def test_texto_com_numero_e_recusado_e_sem_acerto_nao_ha_plano(fila):
    ruim = registrar(LIVRES - 30, 30, resumo="Recupera R$ 900 a mais.")
    modelo = Modelo(*[ruim] * agente_plano.MAXIMO_DE_CHAMADAS)

    with pytest.raises(RespostaInvalida):
        agente_plano.montar(fila, modelo)

    assert "não escreva números" in modelo.textos[1] and modelo.escolhas[-1] == agente_plano.REGISTRAR


def test_o_codigo_do_grupo_nao_chega_a_tela(fila):
    lido = registrar(LIVRES - 30, 30, resumo="Atacar endereco_divergente e depois simular_plano.")
    certo = registrar(LIVRES - 30, 30, motivo="Os casos de endereco_divergente liberam o time mais cedo.")
    modelo = Modelo(lido, certo)

    feito = agente_plano.montar(fila, modelo)

    assert "sem código" in modelo.textos[1]  # ferramenta citada pelo nome: recusado
    assert "endereço divergente" in feito["frentes"][0]["motivo"]  # tipo conhecido: vira o nome


def test_o_script_grava_uma_vez_por_fila_e_o_site_segue_o_plano(pedidos, sem_liberacao, monkeypatch):
    monkeypatch.setattr(planejar_dia, "carregar", lambda: (pedidos, {}))
    monkeypatch.setattr(planejar_dia, "carregar_regras", Regras)
    modelo = Modelo(resposta("simular_plano", {"frentes": frentes(LIVRES, 0)}), registrar(LIVRES - 30, 30))

    feito = planejar_dia.planejar(modelo, no_blob=False)

    assert planejar_dia.planejar(modelo, no_blob=False) is None  # o próprio plano não conta como fila nova
    leitor = planejar_dia.AnalisesNaTela()
    do_site = leitor.aplicar(tuple(montar_fila(pedidos)), Regras())
    tela = plano.na_tela(do_site, leitor.plano())
    assert [(f["grupo"], f["vagas"]) for f in tela["plano"]["frentes"]] == [("endereco_divergente", 30), ("extravio", LIVRES - 30)]
    assert (tela["plano"]["recuperavel"], tela["plano"]["recuperavel_padrao"]) == (
        feito["medida"]["plano"]["recuperavel"], feito["medida"]["padrao"]["recuperavel"]
    )
    assert "SEGREDO" not in json.dumps(tela)


def test_sem_plano_a_tela_diz_que_vale_a_ordem_padrao(fila):
    assert plano.na_tela(fila, None)["plano"] is None


def test_uma_falha_nao_para_o_lote(pedidos, sem_liberacao, monkeypatch, capsys):
    monkeypatch.setattr(planejar_dia, "carregar", lambda: (pedidos, {}))

    assert planejar_dia.planejar_sem_parar(Modelo({"choices": []}), no_blob=False) is None
    assert capsys.readouterr().out.strip() == "O plano do dia falhou: FalhaDoModelo"
