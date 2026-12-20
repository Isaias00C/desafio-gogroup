"""Quem pode sair sem aprovação, o teto por dia e por qual regra um caso vai para uma pessoa.

É regra no código, com os limites de `regras.py`. Nenhum modelo de IA libera nada: ele só
executa o que foi liberado aqui, ou passa o caso para uma pessoa.
"""

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import replace

from services.pedidos import Pedido
from services.premissas import Premissas
from services.regras import Regras
from services.risco import TIPOS_DE_ATRASO, Opcao, avaliar_acao, calcular_risco

ACOES_LIBERAVEIS = frozenset({"reenviar", "refazer_personalizacao"})  # reembolso nunca

# Por que um caso depende de uma pessoa. Frases genéricas, que vão para a tela.
MOTIVOS = {
    "regras_indisponiveis": "As regras não puderam ser lidas: nada que gaste dinheiro sai sozinho.",
    "reembolso": "Reembolso é sempre decidido por uma pessoa.",
    "cliente_com_varias_excecoes": "O cliente tem várias exceções abertas.",
    "em_analise": "Uma pessoa já está cuidando do pedido.",
    "lote_bloqueado": "O lote está bloqueado: reenviar poderia repetir o problema.",
    "so_atraso": "Só há atraso ou rastreio parado, sem prova de extravio.",
    "custa_mais": "A ação custa mais do que se espera recuperar.",
    "acima_do_limite": "A ação custa mais do que o limite para sair sozinha.",
    "segundo_reenvio": "O pedido já foi reenviado uma vez.",
    "atraso_longo_sem_valor": "Há pouco ou nada a recuperar, mas o atraso longo mantém o caso com o time.",
    "aguardando_ia": "A IA ainda não analisou este caso: nada sai sozinho.",
}


def excecoes_abertas(pedidos: Iterable[Pedido]) -> Counter[str]:
    """Quantas exceções cada cliente tem na fila, sem os alarmes falsos."""
    return Counter(p.customer_id for p in pedidos if not p.alarme_falso)


def impedimento(pedido: Pedido, opcao: Opcao, abertas: int, regras: Regras) -> str | None:
    """O código da regra que manda uma ação que gasta dinheiro para uma pessoa. None: sai sozinha."""
    if opcao.acao not in ACOES_LIBERAVEIS:
        return "reembolso"
    if regras.problema:
        return "regras_indisponiveis"
    if abertas >= regras.excecoes_por_cliente:
        return "cliente_com_varias_excecoes"
    if pedido.status == "em_analise":
        return "em_analise"
    if pedido.tipo == "vazamento_produto" and (pedido.sku, pedido.lote) in regras.lotes_bloqueados:
        return "lote_bloqueado"
    if pedido.tipo in TIPOS_DE_ATRASO:
        return "so_atraso"
    if opcao.valor_recuperavel <= 0:
        return "custa_mais"
    # Uma ação mais cara que o teto do dia nunca caberia nele.
    if opcao.custo > min(regras.limite_por_acao, regras.teto_por_dia):
        return "acima_do_limite"
    return None


def reenvio_confirmado(
    pedido: Pedido, excecoes_de_recompra: int, abertas: int, p: Premissas, regras: Regras
) -> tuple[Opcao, str | None]:
    """O reenvio quando a transportadora dá a carga como extraviada: o pedido passa a valer como extravio."""
    perdido = replace(pedido, tipo="extravio")
    opcao = avaliar_acao(perdido, calcular_risco(perdido, excecoes_de_recompra, p), "reenviar", p)
    return opcao, impedimento(perdido, opcao, abertas, regras)


def outra_impressora(pedido: Pedido, acao: str, regras: Regras) -> bool:
    """A refação não bloqueia, mas fica registrado que sai de outra impressora."""
    return (
        acao == "refazer_personalizacao"
        and regras.impressora_com_falha is not None
        and pedido.maquina == regras.impressora_com_falha
    )


def dias_no_teto(custos: Sequence[float], teto: float) -> list[int]:
    """O dia (a partir de 1) de cada ação, na ordem de prioridade recebida.

    Quando a próxima não cabe, o dia fecha: as que recuperam menos não passam na frente.
    Cada custo precisa caber sozinho no teto.
    """
    dias, dia, gasto = [], 1, 0.0
    for custo in custos:
        if round(gasto + custo, 2) > teto:
            dia, gasto = dia + 1, 0.0
        gasto = round(gasto + custo, 2)
        dias.append(dia)
    return dias
