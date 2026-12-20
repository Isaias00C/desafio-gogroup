"""Reserva de vagas do dia para os atrasos mais longos. Os registros são inventados."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from main import app, fila_da_ia, fila_da_regra, obter_investigacoes, obter_operacao
from services import fila as modulo_fila
from services import respostas
from services.operacao import Operacao
from services.pedidos import Cliente
from services.premissas import RESERVA_ATRASO_VAGAS

client = TestClient(app)
pytestmark = pytest.mark.usefixtures("sem_liberacao")

# Extravio precisa de aprovação, então nunca sai sozinho.
ENTREGUE = {"data_entrega": date(2026, 9, 25)}


def capacidade(monkeypatch, vagas_do_dia, reservadas):
    monkeypatch.setattr(modulo_fila, "CAPACIDADE_DIA", vagas_do_dia)
    monkeypatch.setattr(respostas, "CAPACIDADE_DIA", vagas_do_dia)
    monkeypatch.setattr(modulo_fila, "RESERVA_ATRASO_VAGAS", reservadas)


@pytest.fixture
def novo(criar_pedido):
    """Pedido com um cliente próprio, para o valor de um não mudar o do outro."""
    return lambda order_id, **campos: criar_pedido(order_id=order_id, customer_id=f"C-{order_id}", **campos)


def ids(excecoes):
    return [e.pedido.order_id for e in excecoes]


def da_reserva(excecoes):
    return [e.pedido.order_id for e in excecoes if e.reserva_atraso]


@pytest.mark.parametrize(
    ("campos", "entra"),
    [
        ({"dias_atraso": 11}, True),
        ({"dias_atraso": 10}, False),
        ({"dias_atraso": 30, **ENTREGUE}, False),
        ({"tipo": "pagamento_pendente", "status": "aguardando_cliente", "dias_atraso": 30}, False),
        ({"tipo": "atraso_entrega", "dias_atraso": 0}, False),  # alarme falso
        ({"tipo": "atraso_entrega", "dias_atraso": 15}, False),  # a cobrança sai sozinha
        # Já esperava a transportadora: o agente acompanha, e não ocupa vaga do time.
        ({"tipo": "atraso_entrega", "dias_atraso": 15, "status": "aguardando_transportadora"}, False),
    ],
)
def test_quem_entra_na_reserva(novo, campos, entra):
    [excecao] = modulo_fila.montar_fila([novo("T1", **campos)])

    assert modulo_fila.entra_na_reserva(excecao) is entra
    assert excecao.reserva_atraso is entra


def test_entra_mesmo_quando_tratar_custa_mais_do_que_recupera(novo, monkeypatch):
    capacidade(monkeypatch, 2, 1)
    # Sem receita no histórico, não há recompra a perder.
    sem_recompra = Cliente(n_pedidos=1, receita_acumulada=1.0)
    barato = novo("BARATO", tipo="endereco_divergente", valor=1.0, dias_atraso=40, cliente=sem_recompra)
    caros = [novo(f"CARO{n}", valor=500.0) for n in range(3)]

    fila = modulo_fila.montar_fila([barato, *caros])

    assert fila[0].valor_recuperavel < 0
    assert (ids(fila)[0], fila[0].posicao, fila[0].tratar_hoje, fila[0].reserva_atraso) == ("BARATO", 1, True, True)


def test_reserva_para_em_30_e_o_maior_atraso_vem_primeiro(novo):
    atrasados = [novo(f"A{n:02}", valor=20.0, dias_atraso=11 + n) for n in range(40)]
    caros = [novo(f"V{n:03}", valor=500.0) for n in range(200)]

    fila = modulo_fila.montar_fila([*atrasados, *caros])

    assert RESERVA_ATRASO_VAGAS == 30
    hoje = [e for e in fila if e.tratar_hoje]
    assert len(hoje) == 150
    assert da_reserva(hoje) == [f"A{n:02}" for n in range(39, 9, -1)]
    assert ids(hoje[:30]) == da_reserva(hoje)
    assert all(e.pedido.order_id.startswith("V") for e in hoje[30:])
    # Os 10 que sobraram entram no começo do segundo dia.
    assert ids(fila[150:160]) == da_reserva(fila[150:]) == [f"A{n:02}" for n in range(9, -1, -1)]
    assert [e.posicao for e in fila] == list(range(1, 241))


def test_empate_no_atraso_fica_com_o_maior_valor(novo, monkeypatch):
    capacidade(monkeypatch, 1, 1)
    menor = novo("MENOR", valor=50.0, dias_atraso=20)
    maior = novo("MAIOR", valor=80.0, dias_atraso=20)

    for pedidos in ([menor, maior], [maior, menor]):
        assert ids(modulo_fila.montar_fila(pedidos)) == ["MAIOR", "MENOR"]


def test_vaga_que_sobra_volta_para_o_valor(novo, monkeypatch):
    capacidade(monkeypatch, 4, 3)
    atrasado = novo("ATRASADO", valor=20.0, dias_atraso=12)
    outros = [novo(f"V{n}", valor=500.0 - n) for n in range(5)]

    fila = modulo_fila.montar_fila([atrasado, *outros])

    assert ids(e for e in fila if e.tratar_hoje) == ["ATRASADO", "V0", "V1", "V2"]
    assert da_reserva(fila) == ["ATRASADO"]


def test_a_regra_se_repete_a_cada_dia(novo, monkeypatch):
    capacidade(monkeypatch, 3, 1)
    atrasados = [novo(f"A{n}", valor=20.0, dias_atraso=20 - n) for n in range(3)]
    caros = [novo(f"V{n}", valor=500.0 - n) for n in range(6)]

    fila = modulo_fila.montar_fila([*caros, *atrasados])

    assert ids(fila) == ["A0", "V0", "V1", "A1", "V2", "V3", "A2", "V4", "V5"]
    valor = {e.pedido.order_id: e.valor_recuperavel for e in fila}
    primeiro_dia = modulo_fila.curva(fila)[0]
    assert primeiro_dia["nossa_fila"] == round(valor["A0"] + valor["V0"] + valor["V1"], 2)
    assert modulo_fila.comparar_hoje(fila)["nossa_fila"] == primeiro_dia["nossa_fila"]


@pytest.fixture
def com_envio(novo, monkeypatch):
    """Dois pedidos por dia, um reservado, com envios de valor alto entre os escolhidos."""
    capacidade(monkeypatch, 2, 1)
    pedidos = [
        novo(f"ENVIA{n}", tipo="atraso_entrega", dias_atraso=8, valor=3000.0 - n) for n in range(3)
    ] + [novo(f"V{n}", valor=500.0 - n) for n in range(3)]
    pedidos += [novo(f"A{n}", valor=20.0, dias_atraso=20 - n) for n in range(3)]
    return tuple(modulo_fila.montar_fila(pedidos))


def test_enviado_nao_gasta_vaga_e_cada_dia_do_time_tem_reserva(com_envio):
    enviados = {e.pedido.order_id for e in com_envio if e.envio_automatico}
    assert enviados == {"ENVIA0", "ENVIA1", "ENVIA2"}
    time = [e for e in com_envio if not e.envio_automatico]

    assert ids(time) == ["A0", "V0", "A1", "V1", "A2", "V2"]
    assert ids(e for e in com_envio if e.tratar_hoje) == ["A0", "V0"]
    assert not enviados & set(da_reserva(com_envio))


def test_sem_envio_o_time_trata_tudo_e_cada_dia_tambem_tem_reserva(com_envio):
    sem_envio = modulo_fila.ordem_sem_envio(com_envio)

    assert [da_reserva(sem_envio[i : i + 2]) for i in (0, 2, 4)] == [["A0"], ["A1"], ["A2"]]
    primeiros = modulo_fila.na_fila(com_envio)[:2]
    assert ids(sem_envio[:2]) == ids(primeiros)
    curva = modulo_fila.curva(com_envio)
    for dia, ponto in enumerate(curva, start=1):
        assert ponto["nossa_fila"] == modulo_fila.somar_recuperavel(sem_envio[: dia * 2])
    assert curva[0]["nossa_fila"] == modulo_fila.comparar_hoje(com_envio)["nossa_fila"]
    assert curva[0]["nossa_fila_com_envio"] == modulo_fila.comparar_com_envio(com_envio)["nossa_fila_com_envio"]
    assert curva[-1]["nossa_fila"] == curva[-1]["nossa_fila_com_envio"] == curva[-1]["ordem_chegada"]


def test_cenarios_mantem_a_ordem_e_a_reserva(com_envio):
    for cenario in modulo_fila.CENARIOS:
        medidas = modulo_fila.reavaliar(com_envio, cenario.premissas)

        assert ids(medidas) == ids(com_envio)
        assert da_reserva(medidas) == da_reserva(com_envio)


def test_api_mostra_quem_entrou_e_quanto_custa(com_envio):
    app.dependency_overrides[obter_operacao] = lambda: Operacao(com_envio, {})
    app.dependency_overrides[fila_da_ia] = fila_da_regra  # sem a camada da IA
    obter_investigacoes.cache_clear()
    try:
        resumo = client.get("/api/resumo").json()
        pendencias = client.get("/api/pendencias").json()
    finally:
        app.dependency_overrides.clear()
        obter_investigacoes.cache_clear()

    valor = {e.pedido.order_id: e.valor_recuperavel for e in com_envio}
    assert resumo["hoje"]["reserva_atraso"] == 1
    # Sem a reserva, os dois primeiros seriam os de maior valor, mesmo os que sairiam sozinhos.
    assert resumo["hoje"]["custo_reserva_atraso"] == round(
        valor["ENVIA0"] + valor["ENVIA1"] - valor["ENVIA0"] - valor["A0"], 2
    )
    # Com envio, o time faria V0 e V1 no lugar de A0 e V0.
    assert resumo["envio_automatico"]["custo_reserva_atraso"] == round(valor["V1"] - valor["A0"], 2)
    assert [(i["order_id"], i["reserva_atraso"]) for i in pendencias["itens"]] == [("A0", True), ("V0", False)]
    assert pendencias["itens"][0]["motivo"].startswith("Atraso longo")


def test_premissas_da_reserva():
    premissas = {p["codigo"]: p for p in client.get("/api/premissas").json()["premissas"]}

    vagas, dias = premissas["reserva_atraso_vagas"], premissas["reserva_atraso_dias"]
    assert (vagas["fonte"], dias["fonte"]) == ("nossa", "nossa")
    assert "30 das 150" in vagas["valor"]
    assert "Mais de 10 dias úteis" in dias["valor"]
