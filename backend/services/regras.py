"""Os limites do que o agente faz sozinho, lidos da tabela "Limites" de `agente/docs/regras-do-agente.md`.

O arquivo é a fonte única desses valores. Sem ele, ou com um valor inválido, nada que gaste
dinheiro é liberado sozinho, e o problema aparece no log e em /api/health.
"""

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from repositories import regras_md

SECAO = "## Limites"
_DINHEIRO = re.compile(r"R\$ ?(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{2}))?")
_INTEIRO = re.compile(r"[1-9]\d*")
_LOTE = re.compile(r"([A-Z]+-\d+) (L\d+-[A-Z])")
_IMPRESSORA = re.compile(r"IMP-\d{2}")

registro = logging.getLogger(__name__)


@dataclass(frozen=True)
class Regras:
    """Os valores zerados são os de quando não há regras válidas: nada é liberado."""

    limite_por_acao: float = 0.0
    teto_por_dia: float = 0.0
    limite_reembolso: float = 0.0  # só a análise da IA deixa reembolso sair sozinho
    limite_valor_em_risco: float = 0.0  # acima disso, a análise da IA passa para uma pessoa
    excecoes_por_cliente: int = 0
    lotes_bloqueados: frozenset[tuple[str, str]] = frozenset()  # (sku, lote)
    impressora_com_falha: str | None = None
    problema: str | None = None  # por que as regras não valem


class RegraInvalida(ValueError):
    """O texto diz o que está errado, pelo nome da linha."""


def _exigir(padrao: re.Pattern, valor: str) -> re.Match:
    achado = padrao.fullmatch(valor)
    if achado is None:
        raise ValueError(valor)
    return achado


def _dinheiro(valor: str) -> float:
    inteiro, centavos = _exigir(_DINHEIRO, valor).groups()
    return float(f"{inteiro.replace('.', '')}.{centavos or '00'}")


def _inteiro(valor: str) -> int:
    return int(_exigir(_INTEIRO, valor)[0])


def _lotes(valor: str) -> frozenset[tuple[str, str]]:
    return frozenset(_exigir(_LOTE, item.strip()).groups() for item in valor.split(","))


def _impressora(valor: str) -> str:
    return _exigir(_IMPRESSORA, valor)[0]


# nome na tabela -> (campo de Regras, como ler o valor)
LEITORES: dict[str, tuple[str, Callable[[str], object]]] = {
    "limite_por_acao": ("limite_por_acao", _dinheiro),
    "teto_por_dia": ("teto_por_dia", _dinheiro),
    "limite_reembolso": ("limite_reembolso", _dinheiro),
    "valor_em_risco_para_pessoa": ("limite_valor_em_risco", _dinheiro),
    "excecoes_por_cliente": ("excecoes_por_cliente", _inteiro),
    "lote_bloqueado": ("lotes_bloqueados", _lotes),
    "impressora_com_falha": ("impressora_com_falha", _impressora),
}


def _linhas_da_tabela(texto: str) -> list[list[str]]:
    """As células das linhas de dados da tabela da seção, sem o cabeçalho e o separador."""
    linhas = [linha.strip() for linha in texto.splitlines()]
    if SECAO not in linhas:
        raise RegraInvalida(f"falta a seção '{SECAO}'")
    tabela = []
    for linha in linhas[linhas.index(SECAO) + 1 :]:
        if linha.startswith("## "):
            break
        if linha.startswith("|"):
            tabela.append([celula.strip(" `*") for celula in linha.strip("|").split("|")])
    return tabela[2:]


def interpretar(texto: str) -> Regras:
    campos: dict[str, object] = {}
    for celulas in _linhas_da_tabela(texto):
        nome = celulas[0]
        if nome not in LEITORES or len(celulas) < 2:
            raise RegraInvalida(f"linha desconhecida ou incompleta: '{nome}'")
        campo, ler = LEITORES[nome]
        if campo in campos:
            raise RegraInvalida(f"'{nome}' aparece duas vezes")
        try:
            campos[campo] = ler(celulas[1])
        except ValueError:
            raise RegraInvalida(f"valor inválido em '{nome}'") from None
    faltam = [nome for nome, (campo, _) in LEITORES.items() if campo not in campos]
    if faltam:
        raise RegraInvalida(f"faltam: {', '.join(faltam)}")
    return Regras(**campos)


def ler_regras(caminho: Path | None = None) -> Regras:
    """Nunca levanta erro: na dúvida, devolve regras que não liberam nada."""
    texto = regras_md.ler_texto(caminho)
    try:
        if texto is None:
            raise RegraInvalida("o arquivo regras-do-agente.md não pôde ser lido")
        return interpretar(texto)
    except RegraInvalida as erro:
        registro.error("Regras inválidas, nada que gaste dinheiro sai sozinho: %s.", erro)
        return Regras(problema=str(erro))


@lru_cache(maxsize=1)
def carregar_regras() -> Regras:
    return ler_regras()
