"""A IA redige o briefing que o código montou. Uso: uv run python -m scripts.redigir_briefing

Vão para o modelo só os textos com os totais, sem dado de pedido. O resultado só é gravado
se os números forem os mesmos. Rode de novo quando os números mudarem.
"""

import os
from datetime import UTC, datetime

from agente import cliente_groq
from agente.cliente_groq import FalhaDoGroq, LimiteAtingido, SemChave
from agente.redacao import TENTATIVAS, redigir
from agente.ritmo import CotaDoScript, Ritmo
from repositories import briefing_json
from services import briefing, leituras, respostas, simulacao
from services.causas import analisar_causas
from services.fila import montar_fila
from services.pedidos import carregar
from utils.ambiente import carregar_env


def main() -> None:
    carregar_env()
    for nome in ("BLOB_STORE_ID", "BLOB_READ_WRITE_TOKEN"):
        os.environ.pop(nome, None)
    pedidos, _ = carregar()
    fila = tuple(montar_fila(pedidos))
    acompanhamento = simulacao.simular(fila, leituras.carregar_leituras())
    base = briefing.montar(fila, respostas.resumo(fila), acompanhamento, analisar_causas(fila))
    if briefing.aplicar_redacao(base, briefing_json.ler_redacao())["autor"] == "ia":
        print("A redação guardada ainda vale.")
        return
    ritmo = Ritmo(maximo_de_chamadas=TENTATIVAS)
    try:
        redigido = redigir(ritmo, base)
    except (CotaDoScript, LimiteAtingido, FalhaDoGroq, SemChave) as erro:
        print(f"Parou antes do fim: {type(erro).__name__}")
        redigido = None
    if redigido:
        guardada = {
            "entrada": briefing.assinatura(base),
            "modelo": cliente_groq.modelo_atual(),
            "gerado_em": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            **{parte: redigido[parte] for parte in briefing.PARTES},
        }
        briefing_json.gravar_redacao(guardada)
        print("Redação gravada.")
    else:
        print("Sem redação válida: o briefing continua o do código.")
    print(ritmo.relatorio())


if __name__ == "__main__":
    main()
