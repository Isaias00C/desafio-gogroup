import copy
from datetime import date

import pytest

from agente.validacao import ler_argumentos, validar, valores_citados
from services.risco import Opcao

REENVIAR = [Opcao("reenviar", 34.0, 28.91), Opcao("reembolsar", 100.0, -37.09)]
CONSULTADO = "20 GC0000001 R$ 100,00 R$ 34,00 R$ 28,91 R$ 1.234,50 01/09/2026 08/09/2026 10/09/2026"
BOA = {
    "decisao": "reenviar",
    "confianca": "alta",
    "diagnostico": "O pedido foi extraviado.",
    "evidencias": ["Exceção aberta em 10/09/2026."],
    "justificativa": "Reenviar custa R$ 34,00, menos que os R$ 100,00 do reembolso.",
    "mensagem": {
        "destinatario": "cliente",
        "assunto": "Pedido GC0000001",
        "texto": "Olá,\n\nO pedido GC0000001 não chegou. A solução está em análise.\n\nEquipe Marca Teste",
    },
}


def conferir(pedido, opcoes=REENVIAR, texto=None, **campos):
    decisao = copy.deepcopy({**BOA, **campos})
    if texto:
        decisao["mensagem"]["texto"] = texto  # o assunto já traz o número do pedido
    return validar(decisao, pedido, opcoes, CONSULTADO)


@pytest.fixture
def pedido(criar_pedido):
    return criar_pedido(order_id="GC0000001")


def test_decisao_boa_passa(pedido):
    assert conferir(pedido) == []


def test_recusa_acao_fora_das_opcoes_e_campo_faltando(pedido):
    assert "reenviar, reembolsar" in conferir(pedido, decisao="avisar_cliente")[0]
    assert any("diagnostico" in e for e in conferir(pedido, diagnostico=""))
    assert any("evidencias" in e for e in conferir(pedido, evidencias="texto"))
    assert any("mensagem" in e for e in conferir(pedido, mensagem=None))
    assert len(validar({}, pedido, REENVIAR, CONSULTADO)) >= 5


def test_json_invalido():
    assert ler_argumentos("{quebrado") is None
    assert ler_argumentos("[1]") is None
    assert ler_argumentos(None) is None


def test_limpa_tipografia_e_troca_codigos_por_rotulos():
    lido = ler_argumentos('{"decisao": "avisar_cliente", "diagnostico": "reenviá\\u2011lo; atraso_entrega"}')
    assert lido == {"decisao": "avisar_cliente", "diagnostico": "reenviá-lo; atraso na entrega"}


def test_le_valores_em_formato_brasileiro():
    texto = "R$ 1.234,50, R$ -5,00, R$100, 30 reais e R$ 12.34"
    assert valores_citados(texto) == {"1.234,50": 1234.5, "5,00": 5.0, "100": 100.0, "30": 30.0, "12.34": None}


def test_recusa_nome_interno_e_dias_errados(pedido):
    assert conferir(pedido, diagnostico="O status_da_tratativa mudou.")
    assert conferir(pedido, diagnostico="O pedido está aberto há 33 dias.")
    assert conferir(pedido, diagnostico="Há 45 casos parecidos.")
    assert conferir(pedido, diagnostico="Há casos parecidos neste mês.")
    assert conferir(pedido, diagnostico="O pedido está aberto há 20 dias.") == []


def test_recusa_contradicao_em_qualquer_texto(criar_pedido):
    entregue = criar_pedido(order_id="GC0000001", tipo="avaria_transporte", data_entrega=date(2026, 9, 8))
    errado = "O pedido sofreu avaria e ainda não foi entregue."

    assert conferir(entregue, diagnostico=errado)
    assert conferir(entregue, evidencias=[errado])
    assert conferir(entregue, justificativa=errado)
    assert conferir(entregue, texto=errado)


@pytest.mark.parametrize("frase", ["Perda de R$ 66,00.", "Custa R$ 34.00.", "Aberto em 11/09/2026."])
def test_recusa_valor_ou_data_que_nao_foi_consultado(pedido, frase):
    assert conferir(pedido, justificativa=frase)


@pytest.mark.parametrize(
    "texto",
    [
        "Vamos reenviar o seu pedido.",
        "Estamos analisando a solução e precisamos confirmar seu endereço para o reenvio.",
        "Para enviarmos o item faltante, confirme por favor o endereço de entrega.",
        "Seu reembolso foi aprovado.",
        "O produto será reenviado.",
        "Enviaremos uma nova unidade.",
        "Você receberá um novo produto.",
        "Para prosseguirmos com o reenvio, confirme se o endereço está correto.",
        "Garantiremos que o novo produto chegue bem.",
        "O novo item será de outro lote.",
        "A solução sai em até 3 dias úteis.",
        "Teremos uma resposta nas próximas 24 horas.",
        "Olá, Mariana!",
        "Veja em www.exemplo.com.br.",
        "Ligue para (11) 4000-0000.",
        "Rastreie pelo código BR123456789XX.",
        "Olá, [nome do cliente].",
        "O reenvio custa R$ 34,00.",
        "A impressora IMP-00 falhou.",
        "Seu pedido tem valor em risco.",
        "Olá,\n\nAté logo.\n\nAtenciosamente,\nJoana Souza",
    ],
)
def test_recusa_mensagem_que_promete_inventa_ou_vaza(pedido, texto):
    assert conferir(pedido, texto=texto)


@pytest.mark.parametrize(
    "texto",
    [
        "Olá! A solução está em análise e a resposta virá por esta conversa.",
        "Olá, tudo bem? O endereço de entrega continua o mesmo?",
        "O pedido foi devolvido pela transportadora.",
        "O pedido GC0000001, de R$ 100,00, estava previsto para 08/09/2026.",
        "Olá,\n\nSentimos muito.\n\nAtenciosamente,\nEquipe Marca Teste",
    ],
)
def test_aceita_mensagem_correta(pedido, texto):
    assert conferir(pedido, texto=texto) == []


def test_destinatario_combina_com_a_acao(criar_pedido):
    pedido = criar_pedido(order_id="GC0000001", tipo="rastreio_parado", dias_atraso=3)
    cobrar = [Opcao("cobrar_transportadora", 0.0, 5.0)]

    erros = conferir(pedido, cobrar, decisao="cobrar_transportadora", justificativa="O atraso é real.")
    assert erros[0] == "na decisão cobrar_transportadora, a mensagem precisa ir para transportadora"


@pytest.mark.parametrize(
    ("tipo", "acao", "ruim", "boa"),
    [
        (
            "pagamento_pendente", "lembrar_pagamento",
            "Olá, a solução está em análise e a resposta virá por esta conversa.",
            "Olá, o pagamento ainda não foi confirmado. Se ainda quiser o pedido, conclua o pagamento.",
        ),
        (
            "endereco_divergente", "confirmar_endereco",
            "Olá, o endereço não confere. A solução está em análise.",
            "Olá, o endereço tem dados que não conferem. Responda com o endereço completo.",
        ),
        (
            "ruptura_pos_venda", "avisar_cliente",
            "Olá, o pedido não foi entregue e lamentamos o transtorno.",
            "Olá, o produto está sem estoque. Prefere escolher outro, esperar ou cancelar?",
        ),
    ],
)
def test_mensagem_precisa_cumprir_o_papel_da_acao(criar_pedido, tipo, acao, ruim, boa):
    pedido = criar_pedido(order_id="GC0000001", tipo=tipo)
    opcoes = [Opcao(acao, 9.0, 5.0)]

    assert conferir(pedido, opcoes, ruim, decisao=acao, justificativa="É o que falta.")
    assert conferir(pedido, opcoes, boa, decisao=acao, justificativa="É o que falta.") == []


def test_mensagem_precisa_do_numero_do_pedido(pedido):
    mensagem = {"destinatario": "cliente", "assunto": "Seu pedido", "texto": "Olá, a solução está em análise."}
    assert conferir(pedido, mensagem=mensagem) == ["a mensagem precisa citar o número do pedido"]


def test_lote_so_pode_ser_citado_se_for_a_causa(criar_pedido):
    pedido = criar_pedido(order_id="GC0000001", lote="L0000-X")
    texto = "O lote L0000-X tem problema."

    assert conferir(pedido, diagnostico=texto)
    decisao = {**BOA, "diagnostico": texto}
    assert validar(decisao, pedido, REENVIAR, CONSULTADO + " Produto TST-1, lote L0000-X") == []
