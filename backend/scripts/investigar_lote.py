"""O agente investiga os pedidos da lista de hoje, para aprovar ou assumir, na ordem da fila.

Uso: uv run python -m scripts.investigar_lote --maximo 10
A investigação dá a sugestão e a mensagem ao cliente que o operador vê ao abrir o caso.
Pula o que já foi investigado. Grava só em arquivo local, mesmo que o .env aponte para o Blob.
"""

import argparse
import os

from agente.laco import RespostaInvalida
from agente.provedores import FalhaDoModelo, LimiteAtingido, SemChave
from agente.ritmo import CotaDoScript, Ritmo
from services.analises_na_tela import AnalisesNaTela
from services.fila import Excecao, montar_fila
from services.investigacoes import Investigacoes
from services.operacao import Operacao
from services.pedidos import carregar
from services.regras import carregar_regras
from utils.ambiente import carregar_env

CHAMADAS_POR_PEDIDO = 6  # o teto do agente
ESPERA_TOTAL = 600.0  # segundos por pedido, contando as esperas pelo limite por minuto


def pendentes(operacao: Operacao, guardadas: Investigacoes) -> list[Excecao]:
    """A lista de hoje (aprovar e assumir) que ainda não tem investigação vigente."""
    return [e for e in operacao.excecoes if e.tratar_hoje and guardadas.obter(e) is None]


def investigar_lote(operacao: Operacao, guardadas: Investigacoes, ritmo: Ritmo, maximo: int) -> int:
    """Devolve quantos pedidos foram investigados."""
    feitos = 0
    for posicao, excecao in enumerate(pendentes(operacao, guardadas)[:maximo], start=1):
        try:
            guardada = guardadas.investigar(excecao, operacao, ritmo, ESPERA_TOTAL)
        except RespostaInvalida:
            print(f"{posicao}: sem decisão válida", flush=True)
            continue
        except (CotaDoScript, LimiteAtingido, FalhaDoModelo, SemChave) as erro:
            print(f"Parou antes do fim: {type(erro).__name__}")
            break
        feitos += 1
        concorda = "concorda" if guardada["decisao"] == excecao.decisao.acao else "discorda"
        print(f"{posicao}: {concorda}, confiança {guardada['confianca']}", flush=True)
    return feitos


def main() -> None:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--maximo", type=int, default=10, help="pedidos a investigar nesta execução")
    maximo = argumentos.parse_args().maximo

    carregar_env()
    for nome in ("BLOB_STORE_ID", "BLOB_READ_WRITE_TOKEN"):
        os.environ.pop(nome, None)
    pedidos, rotas = carregar()
    operacao = Operacao(AnalisesNaTela().aplicar(tuple(montar_fila(pedidos)), carregar_regras()), rotas)  # a lista do site
    guardadas = Investigacoes()
    ritmo = Ritmo(maximo_de_chamadas=maximo * CHAMADAS_POR_PEDIDO)

    feitos = investigar_lote(operacao, guardadas, ritmo, maximo)

    print(f"{feitos} investigados agora, {len(pendentes(operacao, guardadas))} de hoje ainda sem revisão")
    print(ritmo.relatorio())


if __name__ == "__main__":
    main()
