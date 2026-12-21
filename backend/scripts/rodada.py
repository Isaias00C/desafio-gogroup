"""A rodada diária da IA: analisa o que falta, aplica as travas e registra o envio simulado.

Uso: uv run python -m scripts.rodada [--blob] [--maximo N] [--casos N]
Antes, investiga os padrões das exceções e escreve a política, se os dados mudaram, e monta o plano do dia.
A política já decide a fila inteira. Depois, a IA olha um a um só a lista que o time trata hoje e o que tiver ficado
sem diretriz, até a cota do provedor. Com `--casos N`, completa até N casos com o resto da fila. No fim, refaz o plano com o que sobrou para o time. Pula o que
já foi feito.

Sem `--blob`, usa a pasta dos dados; com ele, lê os pedidos e lê e grava as análises no Vercel Blob, de
onde o site publicado lê. O que aparece no terminal é público (GitHub Actions): só contagens, nunca
dado de pedido.
"""

import argparse
import logging
import os
import warnings
from collections.abc import Sequence
from datetime import UTC, datetime

from agente import analise
from agente.laco import Conversar
from agente.politica import VERSAO as VERSAO_DA_POLITICA
from agente.provedores import PROVEDORES, FalhaDoModelo, SemChave, tem_chave
from agente.ritmo import Ritmo
from agente.roteador import Roteador
from repositories.andamento_json import Andamento
from repositories.armazenamento import ArquivoIndisponivel, ler_do_blob, pasta_da_ia, usa_blob
from repositories.politica_json import ArquivoDaPolitica
from repositories.rodada_json import ArquivoDaRodada
from scripts.analisar_pedidos import ESFORCO, FOLGA_DE_ESPERAS, analisar_lote
from scripts.escrever_politica import escrever
from scripts.investigar_padroes import investigar
from scripts.planejar_dia import planejar_sem_parar
from services.analises import Analises, Contexto, montar_contexto
from services.analises_na_tela import AnalisesNaTela
from services.fila import Excecao, dependem_de_pessoa, montar_fila
from services.pedidos import DadosIndisponiveis, carregar
from services.regras import carregar_regras
from utils.ambiente import carregar_env

# Acima disso, não se marca o caso em análise no Blob: seria uma gravação por caso, e o plano limita.
MAXIMO_COM_ANDAMENTO = 50
VARIAVEIS_DO_BLOB = ("BLOB_STORE_ID", "BLOB_READ_WRITE_TOKEN")


def escolher(
    fila: Sequence[Excecao], contexto: Contexto, analises: Analises, completar: bool = False
) -> list[Excecao]:
    """O que merece um olhar individual: a lista de hoje na ordem dela e depois o que ainda não tem decisão da IA.

    O resto já está decidido pela política. Sem política, é a fila inteira. Com `completar`, o resto entra no fim:
    primeiro o que vai para o time, depois o que a IA resolve. Alarme falso não precisa de um olhar a mais.
    """
    leitor = AnalisesNaTela()
    do_site = leitor.aplicar(tuple(fila), contexto.regras)
    hoje = [e.pedido.order_id for e in dependem_de_pessoa(do_site)]  # a de /api/pendencias
    decididos = leitor.ler(tuple(fila), contexto.regras).keys()
    por_valor = sorted(fila, key=lambda e: e.ordem_valor)
    ordem = [*hoje, *(e.pedido.order_id for e in por_valor if e.pedido.order_id not in decididos)]
    if completar:
        do_time = {e.pedido.order_id for e in do_site if e.regra_pessoa}
        resto = [e.pedido.order_id for e in por_valor if not e.pedido.alarme_falso]
        ordem += sorted(resto, key=lambda o: o not in do_time)
    # O caso como veio dos dados: na fila do site, o custo da ação já traz o cuidado da política.
    originais = {e.pedido.order_id: e for e in fila}
    return analises.pendentes([originais[o] for o in dict.fromkeys(ordem)], contexto)


def rodar(
    conversar: Conversar, no_blob: bool, maximo: int | None = None, completar: bool = False
) -> tuple[int, Exception | None, bool]:
    """Quantos analisou, o erro que parou a rodada e se ainda ficaram casos sem análise."""
    pedidos, rotas = carregar()
    fila = tuple(montar_fila(pedidos))
    politica = ArquivoDaPolitica(VERSAO_DA_POLITICA, no_blob).ultima()
    contexto = montar_contexto(fila, carregar_regras(), rotas=rotas, politica=politica)
    if contexto.regras.problema:
        print("Regras inválidas: tudo vai para uma pessoa.")
    analises = Analises(gravar_no_blob=no_blob)
    pendentes = escolher(fila, contexto, analises, completar)
    casos = pendentes[:maximo]
    ritmo = Ritmo(maximo_de_chamadas=len(casos) * analise.MAXIMO_DE_CHAMADAS + FOLGA_DE_ESPERAS, conversar=conversar)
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


def investigar_padroes(conversar: Conversar, no_blob: bool) -> None:
    """Antes das análises, que gastam a cota até o fim. Uma falha aqui não para a rodada."""
    try:
        feitos = investigar(carregar()[0], conversar, no_blob)
    except Exception as erro:  # o log é público: só o tipo
        print(f"A investigação de padrões falhou: {type(erro).__name__}")
        return
    if feitos is not None:
        print(f"Investigação: {feitos} padrões.")


def escrever_politica(conversar: Conversar, no_blob: bool) -> None:
    """Vem depois das causas, que formam os grupos. Uma falha aqui não para a rodada: vale a política anterior."""
    try:
        nova = escrever(conversar, no_blob)
    except Exception as erro:  # o log é público: só o tipo
        print(f"A política falhou: {type(erro).__name__}")
        return
    if nova is not None:
        print(f"Política: {len(nova['diretrizes'])} diretrizes, {len(nova['mantidas'])} mantidas da anterior, "
              f"{len(nova['sem_diretriz'])} grupos sem diretriz.")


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
    argumentos.add_argument("--casos", type=int, help="analisa até N casos, passando da lista de hoje se precisar")
    opcoes = argumentos.parse_args(argumentos_da_linha)
    calar_bibliotecas()
    try:
        preparar_ambiente(opcoes.blob)
        if not any(tem_chave(provedor) for provedor in PROVEDORES):
            print("A rodada falhou: falta a chave do provedor (ANTHROPIC_API_KEY ou GROQ_API_KEY).")
            return 1
        pedido = opcoes.maximo if opcoes.casos is None else opcoes.casos
        maximo = None if pedido is None else max(0, pedido)
        conversar = Roteador(esforco=ESFORCO)
        if maximo != 0:
            investigar_padroes(conversar, opcoes.blob)
            escrever_politica(conversar, opcoes.blob)
            planejar_sem_parar(conversar, opcoes.blob)
        feitos, parada, sobrou = rodar(conversar, opcoes.blob, maximo, completar=opcoes.casos is not None)
        if feitos:
            planejar_sem_parar(conversar, opcoes.blob)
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
