"""Formatação de números para texto."""


def reais(valor: float) -> str:
    return "R$ " + f"{valor:,.2f}".translate(str.maketrans(",.", ".,"))
