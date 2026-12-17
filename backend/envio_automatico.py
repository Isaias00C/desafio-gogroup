"""Tratativas sem aprovação que saem sozinhas, com envio simulado.

É regra no código, sem IA. Nada é enviado nem gravado: quem foi "enviado" sai da própria
fila da regra, e cada mensagem é um texto fixo montado aqui.
"""

from dados import Pedido
from premissas import STATUS_DE_ESPERA
from validacao import DESTINATARIO_DA_ACAO

NOMES = {
    "cobrar_transportadora": "cobrança à transportadora",
    "confirmar_endereco": "confirmação de endereço",
    "avisar_cliente": "aviso ao cliente",
    "lembrar_pagamento": "lembrete de pagamento",
}
MOTIVOS_PARA_PESSOA = {
    "cobrar_transportadora": "Já está aguardando a transportadora; repetir a cobrança não resolve.",
    "confirmar_endereco": "Já está aguardando o cliente; pedir o endereço de novo não resolve.",
    "avisar_cliente": "Já está aguardando o cliente; mandar outro aviso não resolve.",
    "lembrar_pagamento": "Já está aguardando o cliente; repetir o lembrete não resolve.",
}


def classificar(pedido: Pedido, acao: str, valor_recuperavel: float) -> tuple[bool, str | None]:
    """Devolve se a mensagem sai sozinha e, quando um candidato não sai, o motivo."""
    if pedido.alarme_falso or acao not in STATUS_DE_ESPERA or valor_recuperavel <= 0:
        return False, None
    if pedido.status == STATUS_DE_ESPERA[acao]:
        return False, MOTIVOS_PARA_PESSOA[acao]
    return True, None


def destinatario(acao: str) -> str:
    return DESTINATARIO_DA_ACAO[acao]


def mensagem(pedido: Pedido, acao: str) -> dict[str, str]:
    if acao == "cobrar_transportadora":
        assunto, corpo = _cobranca(pedido)
    else:
        assunto, corpo = _ao_cliente(pedido, acao)
        corpo = f"Olá!\n\n{corpo}"
    return {
        "destinatario": destinatario(acao),
        "assunto": f"Pedido {pedido.order_id}: {assunto}",
        "texto": f"{corpo}\n\nEquipe {pedido.marca}",
    }


def _cobranca(pedido: Pedido) -> tuple[str, str]:
    prometida = pedido.prometida_correta.strftime("%d/%m/%Y")
    if pedido.dias_atraso == 0:
        situacao = (
            f"está com o rastreio parado, ainda dentro do prazo. A data prometida de entrega é {prometida}."
        )
    else:
        dias = "dia útil" if pedido.dias_atraso == 1 else "dias úteis"
        situacao = f"está com {pedido.dias_atraso} {dias} de atraso. A data prometida de entrega era {prometida}."
    return "localização e nova previsão de entrega", (
        f"Olá, {pedido.transportadora}.\n\n"
        f"O pedido {pedido.order_id}, com destino a {pedido.cidade}/{pedido.uf}, {situacao}\n\n"
        "Pedimos que informem a localização atual, o motivo da parada e a nova previsão de entrega."
    )


def _ao_cliente(pedido: Pedido, acao: str) -> tuple[str, str]:
    """Assunto e corpo. Sem nome, prazo, promessa, valor nem causa interna."""
    numero = pedido.order_id
    if acao == "confirmar_endereco":
        return "confirme o endereço de entrega", (
            f"O endereço do pedido {numero} tem dados que não conferem e a entrega está parada.\n\n"
            "Pode responder com o endereço completo: rua, número, complemento, bairro, cidade, estado e CEP?"
        )
    if acao == "lembrar_pagamento":
        return "pagamento ainda não confirmado", (
            f"O pagamento do pedido {numero} ainda não foi confirmado.\n\n"
            "Se você ainda quiser o pedido, é só concluir o pagamento. Se já pagou, responda esta mensagem."
        )
    if pedido.tipo == "ruptura_pos_venda":
        return "produto sem estoque", (
            f"O produto do pedido {numero} está sem estoque e por isso o pedido não foi enviado. "
            "Pedimos desculpas.\n\n"
            "Você prefere escolher outro produto, esperar a reposição ou cancelar o pedido?"
        )
    return "desculpas pelo atraso na entrega", (
        f"O pedido {numero} chegou depois do prazo e pedimos desculpas por isso.\n\n"
        "Está tudo certo com o que você recebeu?"
    )
