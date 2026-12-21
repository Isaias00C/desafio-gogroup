"""A IA redige o briefing que o código montou. Uso: uv run python -m scripts.redigir_briefing

Vão para o modelo só os textos com os totais, sem dado de pedido. O resultado só é gravado
se os números forem os mesmos. Rode de novo quando a frase mudar, como numa causa principal nova: os números o
código atualiza sozinho.
"""

import os
from datetime import UTC, datetime

from agente.provedores import FalhaDoModelo, LimiteAtingido, SemChave
from agente.redacao import TENTATIVAS, redigir
from agente.ritmo import CotaDoScript, Ritmo
from agente.roteador import Medidor
from agente.padroes import VERSAO as VERSAO_DOS_PADROES
from repositories import briefing_json
from repositories.padroes_json import ArquivoDePadroes
from services import briefing, leituras, respostas, simulacao
from services.causas import analisar_causas
from services.analises_na_tela import AnalisesNaTela
from services.fila import montar_fila
from services.pedidos import carregar
from services.regras import carregar_regras
from utils.ambiente import carregar_env


def main() -> None:
    carregar_env()
    for nome in ("BLOB_STORE_ID", "BLOB_READ_WRITE_TOKEN"):
        os.environ.pop(nome, None)
    pedidos, _ = carregar()
    fila = AnalisesNaTela().aplicar(tuple(montar_fila(pedidos)), carregar_regras())  # os mesmos números do site
    acompanhamento = simulacao.simular(fila, leituras.carregar_leituras())
    base = briefing.montar(fila, respostas.resumo(fila), acompanhamento, analisar_causas(fila, ArquivoDePadroes(VERSAO_DOS_PADROES).ultima()))
    if briefing.aplicar_redacao(base, briefing_json.ler_redacao())["autor"] == "ia":
        print("A redação guardada ainda vale.")
        return
    ritmo = Ritmo(maximo_de_chamadas=TENTATIVAS)
    try:
        medidor = Medidor(ritmo)
        redigido = redigir(medidor, base)
    except (CotaDoScript, LimiteAtingido, FalhaDoModelo, SemChave) as erro:
        print(f"Parou antes do fim: {type(erro).__name__}")
        redigido = None
    if redigido:
        guardada = {
            "sobre": briefing.textos(base),
            **medidor.registro(),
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
