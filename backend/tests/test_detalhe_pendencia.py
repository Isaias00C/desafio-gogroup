"""O detalhe de um caso da lista de hoje. Os registros são inventados."""

import json

import pytest
from fastapi.testclient import TestClient

from agente import provedores
from agente.ritmo import Ritmo
from main import app, fila_da_ia, fila_da_regra, obter_investigacoes, obter_operacao
from services import risco
from scripts.investigar_lote import investigar_lote, pendentes
from services import premissas as fixas
from services.decisao import REQUER_APROVACAO, ROTULOS
from services.fila import montar_fila
from services.investigacoes import Investigacoes
from services.liberacao import MOTIVOS
from services.operacao import Operacao
from services.pedidos import Cliente, Rota
from services.premissas import PADRAO
from services.regras import carregar_regras
from utils import rotulos

client = TestClient(app)
pytestmark = pytest.mark.usefixtures("sem_liberacao")

ALTO_VALOR = Cliente(n_pedidos=4, receita_acumulada=2000.0)
POUCO_VALOR = Cliente(n_pedidos=1, receita_acumulada=1.0)
CAMPOS = {
    "order_id", "tipo", "acao", "acao_rotulo", "posicao", "reserva_atraso", "outra_impressora", "excecao",
    "cliente", "probabilidades", "risco", "por_que_pessoa", "opcoes", "outras_excecoes", "sugestao",
    "analise_ia",
}


@pytest.fixture
def fila(criar_pedido):
    """O cliente K tem três exceções abertas e um alarme falso. Z só tem um caso, para assumir."""
    de_k = {"customer_id": "K", "cliente": ALTO_VALOR}
    pedidos = [
        criar_pedido(order_id="A", valor=200.0, dias_atraso=0, produto="Caneca", qtd_itens=2, **de_k),
        criar_pedido(order_id="B", tipo="avaria_transporte", valor=150.0, **de_k),
        criar_pedido(order_id="C", tipo="pagamento_pendente", valor=90.0, status="aguardando_cliente", **de_k),
        criar_pedido(order_id="F", tipo="atraso_entrega", dias_atraso=0, **de_k),  # alarme falso: não é aberta
        criar_pedido(order_id="Y", customer_id="Y", tipo="extravio", valor=300.0),
        criar_pedido(
            order_id="Z", customer_id="Z", tipo="endereco_divergente", valor=1.0, dias_atraso=40, cliente=POUCO_VALOR
        ),
    ]
    todas = tuple(montar_fila(pedidos))
    guardadas = Investigacoes()
    dados = Operacao(todas, {("Transportadora Teste", "SP"): Rota(3, 10.0)})
    app.dependency_overrides[obter_operacao] = lambda: dados
    app.dependency_overrides[obter_investigacoes] = lambda: guardadas
    app.dependency_overrides[fila_da_ia] = fila_da_regra  # sem a camada da IA
    yield dados, guardadas
    app.dependency_overrides.clear()


def da_fila(dados: Operacao, order_id: str):
    return next(e for e in dados.excecoes if e.pedido.order_id == order_id)


def detalhe(order_id: str) -> dict:
    resposta = client.get(f"/api/pendencias/{order_id}")
    assert resposta.status_code == 200
    return resposta.json()


def conversa(*respostas):
    """Um modelo simulado: devolve as respostas na ordem. Nada sai pela rede."""
    restantes = list(respostas)
    return lambda *_, **__: restantes.pop(0)


def chamada(nome, **argumentos):
    funcao = {"name": nome, "arguments": json.dumps(argumentos)}
    mensagem = {"role": "assistant", "tool_calls": [{"id": "1", "type": "function", "function": funcao}]}
    return {"choices": [{"message": mensagem}], "usage": {"total_tokens": 10}}


def investigar(dados: Operacao, guardadas: Investigacoes, order_id: str, **campos) -> None:
    consulta = chamada("consultar_dados", consultas=["consultar_pedido", "consultar_cliente", "avaliar_opcoes"])
    decisao = chamada("registrar_decisao", **{
        "decisao": "reembolsar",
        "confianca": "media",
        "diagnostico": "Pedido extraviado.",
        "evidencias": ["Aberto em 10/09/2026."],
        "justificativa": "O cliente já esperou demais.",
        "mensagem": {
            "destinatario": "cliente",
            "assunto": f"Pedido {order_id}",
            "texto": "Olá, a solução do seu pedido está em análise.",
        },
        **campos,
    })
    guardadas.investigar(da_fila(dados, order_id), dados, conversa(consulta, decisao))


def test_formato_de_um_caso_de_aprovar(fila):
    dados, _ = fila
    e = da_fila(dados, "B")

    corpo = detalhe("B")

    assert set(corpo) == CAMPOS
    assert (corpo["tipo"], corpo["acao"], corpo["acao_rotulo"]) == ("aprovar", "reenviar", "Reenviar o pedido")
    assert (corpo["posicao"], corpo["reserva_atraso"], corpo["outra_impressora"]) == (e.posicao, False, False)
    assert corpo["excecao"] == {
        "tipo": "avaria_transporte",
        "tipo_rotulo": rotulos.TIPOS["avaria_transporte"],
        "status": "aberta",
        "status_rotulo": rotulos.STATUS["aberta"],
        "produto": "Produto de teste",
        "qtd_itens": 1,
        "valor": 150.0,
        "transportadora": "Transportadora Teste",
        "uf": "SP",
        "data_prometida": "2026-09-08",
        "dias_atraso": 0,
        "entregue": False,
    }
    assert corpo["cliente"] == {
        "customer_id": "K",
        "n_pedidos": 4,
        "receita_acumulada": 2000.0,
        "alto_valor": True,
        "receita_alto_valor": 1500.0,
        "excecoes_abertas": 3,
    }


def test_caso_de_assumir_tem_o_mesmo_formato_e_a_regra_do_atraso_longo(fila):
    dados, _ = fila
    corpo = detalhe("Z")

    assert set(corpo) == CAMPOS
    assert (corpo["tipo"], corpo["acao"], corpo["reserva_atraso"]) == ("assumir", "confirmar_endereco", True)
    assert corpo["por_que_pessoa"]["regra"] == "atraso_longo_sem_valor"
    assert corpo["por_que_pessoa"]["rotulo"] == MOTIVOS["atraso_longo_sem_valor"]
    assert corpo["por_que_pessoa"]["motivo"].startswith("Atraso longo")
    assert corpo["sugestao"]["acao"] == "confirmar_endereco"
    assert corpo["cliente"]["alto_valor"] is False
    assert corpo["outras_excecoes"] == []


def test_pedido_que_nao_esta_na_lista_de_hoje_da_404(fila):
    for fora in ("C", "F", "NAO-EXISTE"):  # C é enviado pelo agente, F é alarme falso
        resposta = client.get(f"/api/pendencias/{fora}")
        assert resposta.status_code == 404
        assert resposta.json() == {"detail": "Esse pedido não está na lista de hoje."}


def test_so_abre_o_que_esta_em_pendencias(fila):
    na_lista = {i["order_id"] for i in client.get("/api/pendencias", params={"por_pagina": 150}).json()["itens"]}

    assert na_lista == {"A", "B", "Y", "Z"}
    for order_id in na_lista:
        assert client.get(f"/api/pendencias/{order_id}").status_code == 200


def test_probabilidades_e_risco_sao_os_do_calculo(fila):
    dados, _ = fila
    for order_id in ("A", "B", "Y", "Z"):
        e, corpo = da_fila(dados, order_id), detalhe(order_id)

        assert corpo["risco"] == {
            "cancelamento": e.risco.cancelamento,
            "reenvio": e.risco.reenvio,
            "atendimento": e.risco.atendimento,
            "recompra": e.risco.recompra,
            "total": e.risco.total,
            "valor_recuperavel": e.valor_recuperavel,
        }
        assert corpo["probabilidades"]["cancelar"] == risco.chance_de_desistir(e.pedido, PADRAO)[0]
        assert corpo["probabilidades"]["recompra"] == (0.70 if order_id in ("A", "B") else 0.28)
        assert corpo["probabilidades"]["recompra_mal_resolvido"] == corpo["probabilidades"]["recompra"] / 2


def test_chance_de_cancelar_so_vem_da_tabela_no_atraso(criar_pedido):
    atrasado = criar_pedido(tipo="atraso_entrega", dias_atraso=6)  # faixa de 6 a 10 dias: 22%
    assert risco.chance_de_desistir(atrasado, PADRAO) == (0.22, "tabela_de_atraso")
    for dias, chance in ((1, 0.04), (2, 0.04), (3, 0.10), (5, 0.10), (10, 0.22), (11, 0.40)):
        assert risco.chance_de_desistir(criar_pedido(tipo="rastreio_parado", dias_atraso=dias), PADRAO)[0] == chance
    entregue = criar_pedido(tipo="atraso_entrega", dias_atraso=6, data_entrega=atrasado.data_pedido)
    assert risco.chance_de_desistir(entregue, PADRAO) == (0.0, "entregue")
    # Tipos que a tabela não cobre usam a premissa nossa, qualquer que seja o atraso.
    for tipo in ("extravio", "pagamento_pendente", "endereco_divergente"):
        outro = criar_pedido(tipo=tipo, dias_atraso=30)
        assert risco.chance_de_desistir(outro, PADRAO) == (PADRAO.chance_desistencia, "premissa")


def test_origem_da_chance_de_cancelar_na_api(fila):
    assert detalhe("B")["probabilidades"]["cancelar_origem"] == "premissa"
    assert detalhe("B")["probabilidades"]["cancelar"] == PADRAO.chance_desistencia


def test_chances_de_recompra_vem_das_premissas_do_desafio(criar_pedido):
    assert risco.chance_de_recompra(ALTO_VALOR) == fixas.RECOMPRA_ALTO_VALOR
    assert risco.chance_de_recompra(POUCO_VALOR) == fixas.RECOMPRA_DEMAIS
    limite = Cliente(n_pedidos=1, receita_acumulada=fixas.RECEITA_ALTO_VALOR)  # exatamente 1.500 não é alto valor
    assert risco.chance_de_recompra(limite) == fixas.RECOMPRA_DEMAIS


def test_por_que_ficou_com_uma_pessoa(fila):
    corpo = detalhe("B")["por_que_pessoa"]
    regras = carregar_regras()

    assert corpo["regra"] == "cliente_com_varias_excecoes"
    assert corpo["rotulo"] == MOTIVOS["cliente_com_varias_excecoes"]
    assert corpo["motivo"].endswith("A ação gasta dinheiro e precisa de aprovação.")
    assert MOTIVOS["cliente_com_varias_excecoes"] in corpo["motivo"]
    assert corpo["custo_acao"] == pytest.approx(0.24 * 150 + 10)  # o reenvio custa o CMV do valor mais o frete
    assert (corpo["limite_por_acao"], corpo["teto_por_dia"], corpo["excecoes_por_cliente"]) == (
        regras.limite_por_acao, regras.teto_por_dia, regras.excecoes_por_cliente,
    )
    assert detalhe("Y")["por_que_pessoa"]["regra"] == "acima_do_limite"


def test_opcoes_comparadas_marcam_a_escolhida(fila):
    dados, _ = fila
    e = da_fila(dados, "B")

    opcoes = detalhe("B")["opcoes"]

    assert [o["acao"] for o in opcoes] == [o.acao for o in e.opcoes] == ["reenviar", "reembolsar"]
    assert [o["escolhida"] for o in opcoes] == [True, False]
    for dado, opcao in zip(opcoes, e.opcoes, strict=True):
        assert (dado["custo"], dado["valor_recuperavel"], dado["rotulo"]) == (
            opcao.custo, opcao.valor_recuperavel, ROTULOS[opcao.acao],
        )


def test_outras_excecoes_sao_so_do_mesmo_cliente_sem_o_proprio_pedido_e_sem_alarme_falso(fila):
    dados, _ = fila

    outras = detalhe("A")["outras_excecoes"]

    assert [o["order_id"] for o in outras] == ["B", "C"]  # F é alarme falso; Y e Z são de outros clientes
    c = da_fila(dados, "C")
    assert outras[1] == {
        "order_id": "C",
        "tipo": "pagamento_pendente",
        "tipo_rotulo": rotulos.TIPOS["pagamento_pendente"],
        "dias_atraso": 0,
        "valor": 90.0,
        "acao": "lembrar_pagamento",
        "acao_rotulo": ROTULOS["lembrar_pagamento"],
        "na_lista_de_hoje": c.tratar_hoje,
    }
    assert outras[0]["na_lista_de_hoje"] is True
    assert detalhe("A")["cliente"]["excecoes_abertas"] == 3
    assert detalhe("Y")["outras_excecoes"] == []


def test_sem_investigacao_a_sugestao_e_da_regra_e_nao_ha_mensagem(fila):
    dados, _ = fila
    e = da_fila(dados, "B")

    sugestao = detalhe("B")["sugestao"]

    assert sugestao == {
        "acao": "reenviar",
        "acao_rotulo": "Reenviar o pedido",
        "justificativa": e.decisao.justificativa,
        "origem": "regra",
        "passou_para_pessoa": False,
        "revisao_ia": None,
        "mensagem": None,
    }


def test_com_investigacao_a_sugestao_e_a_mensagem_sao_da_ia(fila):
    dados, guardadas = fila
    investigar(dados, guardadas, "B")

    corpo = detalhe("B")

    assert corpo["sugestao"] == {
        "acao": "reembolsar",
        "acao_rotulo": "Reembolsar o cliente",
        "justificativa": "O cliente já esperou demais.",
        "origem": "ia",
        "passou_para_pessoa": False,
        "revisao_ia": {"concorda": False, "confianca": "media"},
        "mensagem": {
            "destinatario": "cliente",
            "assunto": "Pedido B",
            "texto": "Olá, a solução do seu pedido está em análise.",
        },
    }
    # A decisão da regra não muda: o que o operador aprova continua sendo a da lista.
    assert (corpo["acao"], corpo["tipo"]) == ("reenviar", "aprovar")
    assert detalhe("A")["sugestao"]["origem"] == "regra"


def test_investigacao_de_conta_antiga_nao_vale(fila, criar_pedido):
    dados, guardadas = fila
    investigar(dados, guardadas, "B")
    [mudou] = montar_fila([criar_pedido(order_id="B", tipo="avaria_transporte", valor=151.0)])

    assert guardadas.obter(mudou) is None


def test_o_lote_investiga_tambem_os_de_assumir(fila, monkeypatch):
    dados, guardadas = fila
    ids = [e.pedido.order_id for e in pendentes(dados, guardadas)]

    assert sorted(ids) == ["A", "B", "Y", "Z"]  # aprovar e assumir; nada do que o agente já conduz
    assert da_fila(dados, "Z").decisao.acao not in REQUER_APROVACAO

    consulta = chamada("consultar_dados", consultas=["consultar_pedido", "avaliar_opcoes"])
    decisao = chamada("registrar_decisao", **{
        "decisao": "confirmar_endereco",
        "confianca": "alta",
        "diagnostico": "O endereço não confere.",
        "evidencias": ["Aberto em 10/09/2026."],
        "justificativa": "Sem o endereço certo o pedido não segue.",
        "mensagem": {
            "destinatario": "cliente",
            "assunto": "Pedido Z",
            "texto": "Olá, precisamos confirmar o endereço de entrega do pedido Z. Pode nos enviar o endereço completo?",
        },
    })
    monkeypatch.setattr(provedores, "conversar_groq", conversa(consulta, decisao))
    z = da_fila(dados, "Z")

    assert investigar_lote(Operacao((z,), dados.rotas), guardadas, Ritmo(6), maximo=1) == 1

    sugestao = detalhe("Z")["sugestao"]
    assert (sugestao["origem"], sugestao["acao"]) == ("ia", "confirmar_endereco")
    assert sugestao["revisao_ia"] == {"concorda": True, "confianca": "alta"}
    assert sugestao["mensagem"]["destinatario"] == "cliente"
    assert [e.pedido.order_id for e in pendentes(dados, guardadas)].count("Z") == 0
