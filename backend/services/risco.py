"""Perda esperada de cada pedido e o que cada ação evita.

As mesmas funções servem à regra no código e, depois, ao agente de IA: quem decide
escolhe uma ação, mas os valores saem sempre daqui.
"""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from services import premissas as fixas
from services.pedidos import Cliente, Pedido
from services.premissas import Premissas

# Quem não pede reembolso ainda exige o produto, e a empresa paga o reenvio.
TIPOS_COM_REENVIO = frozenset({
    "extravio",
    "devolvido_transportadora",
    "avaria_transporte",
    "vazamento_produto",
    "item_faltante",
    "falha_personalizacao",
})
TIPOS_DE_ATRASO = frozenset({"atraso_entrega", "rastreio_parado"})
TIPOS_DE_UM_ITEM = frozenset({"item_faltante", "vazamento_produto"})
CONTATOS_COM_CLIENTE = frozenset({"avisar_cliente", "confirmar_endereco", "lembrar_pagamento"})


@dataclass(frozen=True)
class Risco:
    cancelamento: float = 0.0
    reenvio: float = 0.0
    atendimento: float = 0.0
    recompra: float = 0.0

    @property
    def total(self) -> float:
        return round(self.cancelamento + self.reenvio + self.atendimento + self.recompra, 2)


@dataclass(frozen=True)
class Opcao:
    """Uma ação possível para o pedido, já com os números calculados."""

    acao: str
    custo: float
    valor_recuperavel: float


def chance_cancelar_por_atraso(dias: int) -> float:
    if dias <= 0:
        return 0.0
    for limite, chance in fixas.CANCELAMENTO_POR_ATRASO:
        if dias <= limite:
            return chance
    return fixas.CANCELAMENTO_ATRASO_MAXIMO


def alto_valor(cliente: Cliente) -> bool:
    return cliente.receita_acumulada > fixas.RECEITA_ALTO_VALOR


def chance_de_recompra(cliente: Cliente) -> float:
    return fixas.RECOMPRA_ALTO_VALOR if alto_valor(cliente) else fixas.RECOMPRA_DEMAIS


def chance_de_desistir(pedido: Pedido, p: Premissas) -> tuple[float, str]:
    """A chance de o cliente cancelar e de onde ela vem: a tabela de atraso só vale para atraso."""
    if pedido.tipo not in TIPOS_DE_ATRASO:
        return p.chance_desistencia, "premissa"
    if pedido.entregue:
        return 0.0, "entregue"
    return chance_cancelar_por_atraso(pedido.dias_atraso), "tabela_de_atraso"


def valor_afetado(pedido: Pedido) -> float:
    """Parte do valor atingida pelo problema: um item ou o pedido inteiro."""
    if pedido.tipo in TIPOS_DE_UM_ITEM:
        return pedido.valor / (pedido.qtd_itens + pedido.brinde)
    return pedido.valor


def custo_reenvio(pedido: Pedido) -> float:
    return valor_afetado(pedido) * fixas.CMV + pedido.frete


def margem(valor: float, frete: float) -> float:
    return max(0.0, valor * (1 - fixas.CMV) - frete)


def afeta_recompra(pedido: Pedido) -> bool:
    """O cliente foi mal atendido. Não é o caso de quem não pagou nem de quem está no prazo."""
    if pedido.tipo in TIPOS_DE_ATRASO:
        return pedido.dias_atraso > 0
    return pedido.tipo != "pagamento_pendente"


def contar_excecoes_por_cliente(pedidos: Iterable[Pedido]) -> Counter[str]:
    return Counter(p.customer_id for p in pedidos if afeta_recompra(p))


def perda_de_recompra(pedido: Pedido, excecoes_do_cliente: int, p: Premissas) -> float:
    """O cliente só deixa de recomprar uma vez: a perda se divide entre as exceções dele."""
    if not afeta_recompra(pedido):
        return 0.0
    cliente = pedido.cliente
    chance = chance_de_recompra(cliente)
    ticket = cliente.receita_acumulada / max(1, cliente.n_pedidos)
    valor = margem(ticket, pedido.frete) * p.recompras_por_cliente
    return chance * fixas.QUEDA_RECOMPRA * valor / max(1, excecoes_do_cliente)


def calcular_risco(pedido: Pedido, excecoes_do_cliente: int, p: Premissas) -> Risco:
    """Perda esperada se ninguém tratar o pedido."""
    if pedido.tipo == "pagamento_pendente":
        perda = p.chance_desistencia * margem(pedido.valor, pedido.frete)
        return Risco(cancelamento=round(perda, 2))

    desiste, _ = chance_de_desistir(pedido, p)
    recebe_reenvio = 1 - desiste if pedido.tipo in TIPOS_COM_REENVIO else 0.0

    return Risco(
        cancelamento=round(desiste * valor_afetado(pedido), 2),
        reenvio=round(recebe_reenvio * custo_reenvio(pedido), 2),
        atendimento=round((desiste + recebe_reenvio) * fixas.CUSTO_CONTATO, 2),
        recompra=round(perda_de_recompra(pedido, excecoes_do_cliente, p), 2),
    )


def provavel_extravio(pedido: Pedido) -> bool:
    """Atraso na última faixa do desafio, sem entrega: o pedido pode não chegar mais."""
    ultima_faixa = fixas.CANCELAMENTO_POR_ATRASO[-1][0]
    return pedido.tipo in TIPOS_DE_ATRASO and not pedido.entregue and pedido.dias_atraso > ultima_faixa


def acoes_possiveis(pedido: Pedido) -> list[str]:
    if pedido.alarme_falso:
        return ["encerrar_alarme_falso"]
    if pedido.tipo in TIPOS_DE_ATRASO:
        if pedido.entregue:
            return ["avisar_cliente"]
        return ["cobrar_transportadora", "reenviar"] if provavel_extravio(pedido) else ["cobrar_transportadora"]
    if pedido.tipo == "falha_personalizacao":
        return ["refazer_personalizacao", "reembolsar"]
    if pedido.tipo in TIPOS_COM_REENVIO:
        return ["reenviar", "reembolsar"]
    return {
        "ruptura_pos_venda": ["avisar_cliente", "reembolsar"],
        "endereco_divergente": ["confirmar_endereco"],
        "pagamento_pendente": ["lembrar_pagamento"],
    }[pedido.tipo]


def custo_da_acao(pedido: Pedido, acao: str) -> float:
    if acao in ("reenviar", "refazer_personalizacao"):
        return custo_reenvio(pedido)
    if acao == "reembolsar":
        return valor_afetado(pedido)
    if acao in CONTATOS_COM_CLIENTE:
        return fixas.CUSTO_CONTATO
    return 0.0


def avaliar_acao(pedido: Pedido, risco: Risco, acao: str, p: Premissas) -> Opcao:
    """A ação evita a perda quando funciona, mas o custo é pago sempre. Pode dar negativo."""
    custo = custo_da_acao(pedido, acao)
    return Opcao(acao, round(custo, 2), round(p.eficacia(acao) * risco.total - custo, 2))


def trocar_custo(opcoes: Iterable[Opcao], acao: str, custo: float, risco: Risco, p: Premissas) -> tuple[Opcao, ...]:
    """As mesmas opções, com o custo da ação decidida já contando os cuidados dela (o frete de outra transportadora)."""
    return tuple(
        Opcao(acao, custo, round(p.eficacia(acao) * risco.total - custo, 2)) if o.acao == acao else o for o in opcoes
    )


def avaliar_opcoes(pedido: Pedido, risco: Risco, p: Premissas) -> list[Opcao]:
    return [avaliar_acao(pedido, risco, acao, p) for acao in acoes_possiveis(pedido)]
