from datetime import date

import pytest

from agente.fatos import contradicoes, descrever
from services.pedidos import Cliente

ENTREGA = date(2026, 9, 8)


@pytest.fixture
def entregue(criar_pedido):
    return criar_pedido(tipo="avaria_transporte", data_entrega=ENTREGA)


@pytest.fixture
def atrasado(criar_pedido):
    return criar_pedido(tipo="atraso_entrega", dias_atraso=16)


def test_descreve_os_quatro_casos(criar_pedido, entregue, atrasado):
    assert descrever(entregue)[0] == "O pedido JÁ FOI ENTREGUE ao cliente em 08/09/2026."
    assert "NO PRAZO" in descrever(entregue)[1]
    assert descrever(atrasado)[0] == "O pedido NÃO FOI ENTREGUE até hoje, 30/09/2026."
    assert "16 dias úteis de atraso" in descrever(atrasado)[1]
    assert "1 dia útil de atraso" in descrever(criar_pedido(data_entrega=ENTREGA, dias_atraso=1))[1]
    assert "Ainda está NO PRAZO" in descrever(criar_pedido())[1]
    assert descrever(atrasado)[2] == "O problema foi registrado em 10/09/2026, há 20 dias."


@pytest.mark.parametrize(
    "frase",
    [
        # As duas frases que passaram no teste real, com outro número de pedido.
        "Identificamos que seu pedido GC0000001 sofreu avaria durante o transporte e ainda não foi entregue.",
        "Sofreu avaria no transporte, permanecendo aberto por 49 dias sem entrega concluída.",
        "O pedido não chegou ao cliente.",
        "O produto ainda não foi entregue.",
        "O cliente não recebeu o pedido.",
        "Não há registro de entrega.",
        "A entrega ainda não foi concluída.",
        "O pedido segue em trânsito.",
        "O pedido está atrasado.",
        "Chegou com 3 dias úteis de atraso.",
        "Foi entregue em 10/09/2026.",
        "O prazo era 05/09/2026.",
        "É um cliente de alto valor.",
    ],
)
def test_recusa_o_que_nega_um_pedido_entregue_no_prazo(entregue, frase):
    assert contradicoes(frase, entregue)


@pytest.mark.parametrize(
    "frase",
    [
        "O pedido foi entregue em 08/09/2026, no prazo, mas chegou avariado.",
        "O pedido chegou no prazo, que era 08/09/2026.",
        "Não houve atraso.",
        "O novo produto ainda não foi entregue.",
        "Não é um cliente de alto valor.",
    ],
)
def test_aceita_o_que_confirma_um_pedido_entregue_no_prazo(entregue, frase):
    assert contradicoes(frase, entregue) == []


@pytest.mark.parametrize(
    "frase",
    [
        "O item que faltou ainda não foi entregue.",
        "O brinde do seu pedido GC0000001 não chegou.",
        "O cliente não recebeu o brinde.",
        "O pedido chegou, mas um dos itens não foi entregue.",
    ],
)
def test_item_que_faltou_pode_nao_ter_chegado(criar_pedido, entregue, frase):
    faltante = criar_pedido(tipo="item_faltante", data_entrega=ENTREGA)

    assert contradicoes(frase, faltante) == []
    assert contradicoes("O pedido ainda não foi entregue.", faltante)


@pytest.mark.parametrize(
    "frase",
    [
        "O pedido foi entregue em 10/09/2026.",
        "O pedido já foi entregue.",
        "O pedido chegou danificado.",
        "O cliente já recebeu o pedido.",
        "O pedido está no prazo.",
        "Não há atraso.",
        "Está com 20 dias de atraso.",
    ],
)
def test_recusa_o_que_nega_um_pedido_atrasado_e_nao_entregue(atrasado, frase):
    assert contradicoes(frase, atrasado)


@pytest.mark.parametrize(
    "frase",
    [
        "O pedido não foi entregue e está com 16 dias úteis de atraso.",
        "O pedido deveria ter sido entregue em 08/09/2026.",
        "O pedido não foi entregue no prazo.",
        "Confirme se o pedido foi entregue.",
        "O pedido foi entregue a outro endereço?",
        "Foi entregue à transportadora.",
        "O prazo contratado é de 3 dias úteis.",
        "Assim que o pedido for entregue, encerramos o caso.",
    ],
)
def test_aceita_o_que_confirma_um_pedido_atrasado(atrasado, frase):
    assert contradicoes(frase, atrasado) == []


def test_alarme_falso_pode_ser_chamado_de_atraso_registrado(criar_pedido):
    alarme = criar_pedido(tipo="atraso_entrega", data_entrega=ENTREGA)

    assert contradicoes("Foi registrado como atraso na entrega, mas chegou no prazo.", alarme) == []
    assert contradicoes("O pedido não está atrasado.", alarme) == []
    assert contradicoes("O pedido chegou atrasado.", alarme)


def test_cliente_de_alto_valor_confirmado(criar_pedido):
    pedido = criar_pedido(cliente=Cliente(10, 2000.0))
    assert contradicoes("É um cliente de alto valor.", pedido) == []
