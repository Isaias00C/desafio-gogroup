"""Quanto trabalho um caso dá para uma pessoa resolver. A fila trata os mais simples primeiro.

Quem classifica é a IA, na análise do pedido. As análises gravadas antes desse campo recebem uma
estimativa do código, pela confiança e pelas travas, até o caso ser analisado de novo.
"""

from collections.abc import Sequence

NIVEIS = ("simples", "media", "complexa")  # a ordem é a da fila
SEM_ANALISE = NIVEIS.index("media")  # o que a IA não viu não passa na frente nem vai para o fim

_COMPLEXAS = frozenset({"mencao_juridica", "resposta_reprovada", "texto_reprovado"})


def classificar(nivel: str | None, confianca: str | None, travas: Sequence[str]) -> tuple[str, str]:
    """O nível e quem o deu: `ia` ou `estimativa`."""
    if nivel in NIVEIS:
        return nivel, "ia"
    if confianca == "baixa" or _COMPLEXAS & set(travas):
        return "complexa", "estimativa"
    if confianca == "alta" and len(travas) <= 1:
        return "simples", "estimativa"
    return "media", "estimativa"
