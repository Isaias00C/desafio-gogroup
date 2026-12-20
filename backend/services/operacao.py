"""Tudo o que foi carregado e calculado, usado pelas rotas e pelo agente."""

from dataclasses import dataclass

from services.fila import Excecao
from services.pedidos import Rotas


@dataclass(frozen=True)
class Operacao:
    """Tudo o que foi carregado e calculado: a fila e as condições das transportadoras."""

    excecoes: tuple[Excecao, ...]
    rotas: Rotas
