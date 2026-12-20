"""Mensagens que podem sair sozinhas, com envio simulado.

Aqui é só a regra, sem IA: `enviado` quer dizer que a mensagem pode sair sem uma pessoa, e
o cálculo parte disso. No site, quem decide e manda é a análise da IA (`services.fila_da_ia`).
"""

from services.pedidos import Pedido
from services.premissas import RESERVA_ATRASO_ACIMA_DE, STATUS_DE_ESPERA


def atraso_longo_sem_entrega(pedido: Pedido) -> bool:
    """Quem tem vaga reservada no time. Sem pagamento, o cliente não está esperando."""
    return (
        pedido.dias_atraso > RESERVA_ATRASO_ACIMA_DE
        and not pedido.entregue
        and pedido.tipo != "pagamento_pendente"
    )


def _nao_compensa_enviar(pedido: Pedido, acao: str) -> bool:
    """Sem valor a recuperar, só o lembrete e o aviso de atraso já entregue deixam de sair."""
    return acao == "lembrar_pagamento" or (acao == "avisar_cliente" and pedido.tipo != "ruptura_pos_venda")


def classificar(pedido: Pedido, acao: str, valor_recuperavel: float) -> str | None:
    """`enviado`, `esperando` (já esperava resposta; o agente acompanha), `nao_enviado` (só registrado) ou None
    (não é mensagem, ou fica com o time)."""
    if pedido.alarme_falso or acao not in STATUS_DE_ESPERA:
        return None
    if valor_recuperavel <= 0:
        if atraso_longo_sem_entrega(pedido):
            return None
        if _nao_compensa_enviar(pedido, acao):
            return "nao_enviado"
    return "esperando" if pedido.status == STATUS_DE_ESPERA[acao] else "enviado"
