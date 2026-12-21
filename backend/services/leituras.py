"""Quais leituras da IA valem e quanto elas acertam.

O servidor só lê o arquivo, sem rede; quem gera é o script `scripts/gerar_leituras.py`.
"""

from functools import lru_cache

from agente.leituras import assinatura
from repositories import leituras_json
from services import casos
from services.prazos import HOJE
from services.simulacao import CATALOGO


def combinacoes() -> list[tuple[str, str]]:
    return [(tipo, codigo) for tipo, respostas in CATALOGO.items() for codigo in respostas]


def leu_certo(tipo: str, codigo: str, leitura: dict) -> bool:
    return leitura["leitura"] == CATALOGO[tipo][codigo].lido


def acertou(tipo: str, codigo: str, passo: str, acao: str | None) -> bool:
    """Compara um passo com o esperado do catálogo, que o modelo não vê."""
    esperada = CATALOGO[tipo][codigo]
    if passo != esperada.esperado:
        return False
    return esperada.acao_esperada is None or acao == esperada.acao_esperada


def passo_do_caso(tipo: str, codigo: str, leitura: dict) -> tuple[str, str | None]:
    """O que o caso faz de fato com esta leitura, depois das travas: o passo e a ação a aprovar."""
    return passo_do_texto(tipo, CATALOGO[tipo][codigo].texto, leitura)


def passo_do_texto(tipo: str, resposta: str, leitura: dict | None) -> tuple[str, str | None]:
    caso = casos.Caso("medida", tipo, HOJE, entregue=False)
    casos.aplicar_resposta(caso, resposta, leitura, 1)
    return caso.historico[-1][1], caso.proposta


def vigentes(guardadas: dict[str, dict]) -> dict[str, dict]:
    """Só as leituras feitas com o texto que vale hoje."""
    return {
        f"{tipo}/{codigo}": guardadas[f"{tipo}/{codigo}"]
        for tipo, codigo in combinacoes()
        if guardadas.get(f"{tipo}/{codigo}", {}).get("entrada") == assinatura(tipo, codigo)
    }


@lru_cache(maxsize=1)
def carregar_leituras() -> dict[str, dict]:
    return vigentes(leituras_json.ler_arquivo())
