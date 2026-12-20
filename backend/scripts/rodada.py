"""A rodada diária da IA: analisa o que falta, aplica as travas e registra o envio simulado.

Uso: uv run python -m scripts.rodada [--blob] [--maximo N]
Primeiro os casos da lista de hoje, depois o resto da fila, até a cota do provedor. Pula o que já foi
feito. Sem `--blob`, usa a pasta dos dados; com ele, lê os pedidos e lê e grava as análises no Vercel
Blob, de onde o site publicado lê. O que aparece no terminal é público (GitHub Actions): só contagens,
nunca dado de pedido.
"""

import argparse
import logging
import os
import warnings
from collections.abc import Sequence
from datetime import UTC, datetime

from agente import analise
from agente.laco import Conversar
from agente.provedores import PROVEDORES, FalhaDoModelo, SemChave, tem_chave
from agente.ritmo import Ritmo
from agente.roteador import Roteador
from repositories.andamento_json import Andamento
from repositories.armazenamento import ArquivoIndisponivel, ler_do_blob, pasta_da_ia, usa_blob
from repositories.rodada_json import ArquivoDaRodada
from scripts.analisar_pedidos import ESFORCO, FOLGA_DE_ESPERAS, analisar_lote
from services.analises import Analises, Contexto, montar_contexto
from services.analises_na_tela import AnalisesNaTela
from services.fila import Excecao, dependem_de_pessoa, montar_fila
from services.pedidos import DadosIndisponiveis, carregar
from services.regras import carregar_regras
from utils.ambiente import carregar_env

# Acima disso, não se marca o caso em análise no Blob: seria uma gravação por caso, e o plano limita.
MAXIMO_COM_ANDAMENTO = 50
VARIAVEIS_DO_BLOB = ("BLOB_STORE_ID", "BLOB_READ_WRITE_TOKEN")


def escolher(fila: Sequence[Excecao], contexto: Contexto, analises: Analises) -> list[Excecao]:
    """O que falta analisar: a lista de hoje na ordem dela e depois o resto, por prioridade."""
    hoje = dependem_de_pessoa(AnalisesNaTela().aplicar(tuple(fila), contexto.regras))  # a de /api/pendencias
    na_lista = {e.pedido.order_id for e in hoje}
    resto = sorted((e for e in fila if e.pedido.order_id not in na_lista), key=lambda e: e.ordem_valor)
    return analises.pendentes([*hoje, *resto], contexto)


def rodar(conversar: Conversar, no_blob: bool, maximo: int | None = None) -> tuple[int, Exception | None, bool]:
    """Quantos analisou, o erro que parou a rodada e se ainda ficaram casos sem análise."""
    pedidos, _ = carregar()
    fila = tuple(montar_fila(pedidos))
    contexto = montar_contexto(fila, carregar_regras())
    if contexto.regras.problema:
        print("Regras inválidas: tudo vai para uma pessoa.")
    analises = Analises(gravar_no_blob=no_blob)
    pendentes = escolher(fila, contexto, analises)
    casos = pendentes[:maximo]
    ritmo = Ritmo(maximo_de_chamadas=len(casos) * analise.TENTATIVAS + FOLGA_DE_ESPERAS, conversar=conversar)
    try:
        feitos, parada = analisar_lote(
            casos, analises, contexto, ritmo, detalhar=False, andamento=Andamento(no_blob and len(casos) <= MAXIMO_COM_ANDAMENTO)
        )
        analises.fechar(fila, contexto, registrar_envios=True)
    finally:
        analises.enviar()  # o que já foi analisado não se perde, mesmo se algo falhar depois
    quando = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    ArquivoDaRodada(no_blob).registrar(quando, feitos)
    return feitos, parada, feitos < len(pendentes)


def preparar_ambiente(no_blob: bool) -> None:
    carregar_env()
    pasta_da_ia().mkdir(parents=True, exist_ok=True)  # no GitHub a pasta dos dados não existe
    if not no_blob:
        for nome in VARIAVEIS_DO_BLOB:
            os.environ.pop(nome, None)
        return
    if not usa_blob():
        raise ArquivoIndisponivel("--blob pede a variável BLOB_READ_WRITE_TOKEN.")
    ler_do_blob("execucoes.json")  # sem conseguir ler o que o agente já mandou, melhor nem começar


def calar_bibliotecas() -> None:
    """Só os avisos do nosso código chegam ao log: os das bibliotecas podem citar o que foi lido."""
    saida = logging.StreamHandler()
    saida.addFilter(lambda r: r.name.split(".")[0] in ("agente", "repositories", "services"))
    logging.getLogger().addHandler(saida)
    warnings.simplefilter("ignore")


def main(argumentos_da_linha: Sequence[str] | None = None) -> int:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--blob", action="store_true", help="lê e grava no Vercel Blob, como o site publicado")
    argumentos.add_argument("--maximo", type=int, help="no máximo quantos casos; sem isso, até a cota")
    opcoes = argumentos.parse_args(argumentos_da_linha)
    calar_bibliotecas()
    try:
        preparar_ambiente(opcoes.blob)
        if not any(tem_chave(provedor) for provedor in PROVEDORES):
            print("A rodada falhou: falta a chave do provedor (GROQ_API_KEY).")
            return 1
        maximo = None if opcoes.maximo is None else max(0, opcoes.maximo)
        feitos, parada, sobrou = rodar(Roteador(esforco=ESFORCO), opcoes.blob, maximo)
    except (ArquivoIndisponivel, DadosIndisponiveis) as erro:
        print(f"A rodada falhou: {erro}")
        return 1
    except Exception as erro:  # o log é público: só o tipo, sem mensagem nem pilha
        print(f"A rodada falhou: {type(erro).__name__}")
        return 1
    print(f"Rodada terminada: {feitos} analisados." + (" Ainda há casos para a próxima." if sobrou else ""))
    # Cota acabada é esperada. Chave recusada ou serviço fora do ar marca a execução como falha.
    return 1 if isinstance(parada, (FalhaDoModelo, SemChave)) else 0


if __name__ == "__main__":
    raise SystemExit(main())
