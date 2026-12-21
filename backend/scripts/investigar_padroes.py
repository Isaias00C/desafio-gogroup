"""O agente descobre as 5 maiores causas das exceções. Uso: uv run python -m scripts.investigar_padroes [--blob]

Vão para o modelo só contagens. Se os dados não mudaram desde a última investigação, não chama o
modelo; `--de-novo` força. A rodada diária também faz isto, antes de analisar os pedidos.
"""

import argparse
import hashlib
from collections.abc import Sequence
from datetime import UTC, datetime

from agente import padroes as agente_padroes
from agente.laco import Conversar
from agente.ritmo import Ritmo
from agente.roteador import Medidor, Roteador
from repositories.armazenamento import pasta_da_ia
from repositories.padroes_json import ArquivoDePadroes
from services.fila import montar_fila
from services.pedidos import Pedido, carregar
from utils.ambiente import carregar_env


def _assinatura(pedidos: Sequence[Pedido]) -> str:
    linhas = sorted(repr((p.tipo, p.transportadora, p.uf, p.cd, p.turno, p.maquina, p.sku, p.lote, p.marca,
                          p.alarme_falso)) for p in pedidos)
    return hashlib.sha256("\n".join(linhas).encode()).hexdigest()[:16]


def investigar(pedidos: Sequence[Pedido], conversar: Conversar, no_blob: bool, de_novo: bool = False) -> int | None:
    """Quantos padrões gravou; None se a investigação dos mesmos dados já existia."""
    arquivo = ArquivoDePadroes(agente_padroes.VERSAO, no_blob)
    assinatura, anterior = _assinatura(pedidos), arquivo.ultima()
    if not de_novo and anterior and anterior.get("assinatura") == assinatura:
        return None
    medidor = Medidor(conversar)
    riscos = {e.pedido.order_id: e.risco.total for e in montar_fila(pedidos)}  # o valor em risco, como na tela
    achado = agente_padroes.investigar(pedidos, Ritmo(agente_padroes.MAXIMO_DE_CHAMADAS + 4, medidor), riscos)
    arquivo.registrar({
        **medidor.registro(), **achado, "assinatura": assinatura,
        "feito_em": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    })
    return len(achado["padroes"])


def main() -> None:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--blob", action="store_true", help="grava no Vercel Blob, como o site publicado lê")
    argumentos.add_argument("--de-novo", action="store_true", help="investiga mesmo sem os dados terem mudado")
    opcoes = argumentos.parse_args()
    carregar_env()
    pasta_da_ia().mkdir(parents=True, exist_ok=True)
    pedidos, _ = carregar()
    feitos = investigar(pedidos, Roteador(), opcoes.blob, opcoes.de_novo)
    print("Os dados não mudaram: nada a investigar." if feitos is None else f"{feitos} padrões registrados.")


if __name__ == "__main__":
    main()
