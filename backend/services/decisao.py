"""Escolha da tratativa.

Quem decide é um `Decisor`: recebe o pedido, o risco e as opções já calculadas e devolve
uma delas com a justificativa. Hoje só existe a regra; o agente de IA entra como outro
`Decisor`, passado para `fila.montar_fila`.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from services.pedidos import Pedido
from services.risco import TIPOS_DE_UM_ITEM, Opcao, Risco
from utils.formato import reais

ROTULOS = {
    "encerrar_alarme_falso": "Encerrar alarme falso",
    "cobrar_transportadora": "Cobrar a transportadora",
    "avisar_cliente": "Avisar o cliente",
    "confirmar_endereco": "Confirmar o endereço",
    "lembrar_pagamento": "Lembrar do pagamento",
    "reenviar": "Reenviar o pedido",
    "refazer_personalizacao": "Refazer a personalização",
    "reembolsar": "Reembolsar o cliente",
}
# Avisar o cliente quer dizer coisas diferentes: a tela diz o quê.
ROTULOS_POR_TIPO = {("avisar_cliente", "ruptura_pos_venda"): "Avisar o cliente da falta de estoque"}


def rotulo_da_acao(acao: str, tipo: str) -> str:
    return ROTULOS_POR_TIPO.get((acao, tipo)) or ROTULOS[acao]


REQUER_APROVACAO = frozenset({"reenviar", "refazer_personalizacao", "reembolsar"})

PROBLEMAS = {
    "extravio": "Pedido extraviado",
    "devolvido_transportadora": "Pedido devolvido pela transportadora",
    "avaria_transporte": "Chegou avariado",
    "vazamento_produto": "Chegou com vazamento",
    "item_faltante": "Chegou com item faltando",
    "falha_personalizacao": "A personalização falhou",
    "ruptura_pos_venda": "Produto sem estoque",
}
VERBOS = {"reenviar": "reenviar", "refazer_personalizacao": "refazer", "reembolsar": "reembolsar"}


@dataclass(frozen=True)
class Decisao:
    acao: str
    origem: Literal["regra", "ia"]
    justificativa: str


Decisor = Callable[[Pedido, Risco, list[Opcao]], Decisao]


def decidir_por_regra(pedido: Pedido, risco: Risco, opcoes: list[Opcao]) -> Decisao:
    """Fica com a opção que mais recupera; no empate, com a primeira."""
    melhor = max(opcoes, key=lambda opcao: opcao.valor_recuperavel)
    return Decisao(melhor.acao, "regra", _justificar(pedido, melhor, opcoes))


def _dias(quantidade: int) -> str:
    return f"{quantidade} dia útil" if quantidade == 1 else f"{quantidade} dias úteis"


def _justificar(pedido: Pedido, escolhida: Opcao, opcoes: list[Opcao]) -> str:
    atraso = _dias(pedido.dias_atraso)
    if pedido.alarme_falso:
        situacao = "foi entregue no prazo" if pedido.entregue else "ainda está no prazo"
        return f"O pedido {situacao} pela conta em dias úteis"
    if pedido.tipo == "atraso_entrega":
        if pedido.entregue:
            return f"Entregue com {atraso} de atraso; resta cuidar da relação com o cliente"
        return f"Está com {atraso} de atraso e ainda não chegou{_reenvio_no_atraso(escolhida)}"
    if pedido.tipo == "rastreio_parado":
        if pedido.dias_atraso == 0:
            return "O rastreio parou, mas o pedido ainda está no prazo"
        return f"O rastreio parou e o pedido está com {atraso} de atraso{_reenvio_no_atraso(escolhida)}"
    if pedido.tipo == "endereco_divergente":
        return "O pedido não segue sem o endereço certo"
    if pedido.tipo == "pagamento_pendente":
        return "A venda só se confirma com o pagamento"
    if escolhida.acao == "avisar_cliente":
        return "Produto sem estoque; oferecer troca ou espera evita parte dos reembolsos"
    return _comparar_custos(pedido, escolhida, opcoes)


def _reenvio_no_atraso(escolhida: Opcao) -> str:
    if escolhida.acao != "reenviar":
        return ""
    return "; o extravio é provável e reenviar recupera mais do que cobrar a transportadora"


def _comparar_custos(pedido: Pedido, escolhida: Opcao, opcoes: list[Opcao]) -> str:
    problema = PROBLEMAS[pedido.tipo]
    if pedido.tipo == "item_faltante" and pedido.brinde:
        problema += " (havia brinde no pedido, confirme o que faltou)"
    alvo = " o item" if pedido.tipo in TIPOS_DE_UM_ITEM else ""
    texto = f"{problema}; {VERBOS[escolhida.acao]}{alvo} custa {reais(escolhida.custo)}"
    mais_caras = [o for o in opcoes if o.acao in VERBOS and o.custo > escolhida.custo]
    if mais_caras:
        texto += f", menos que {VERBOS[mais_caras[0].acao]} ({reais(mais_caras[0].custo)})"
    return texto
