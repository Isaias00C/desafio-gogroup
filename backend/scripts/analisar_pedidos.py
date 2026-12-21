"""A IA analisa uma amostra de pedidos e o código aplica as travas. Nenhum e-mail sai: o envio é simulado.

Uso: uv run python -m scripts.analisar_pedidos --maximo 50
`--hoje` troca a amostra pelos casos da lista de hoje, na ordem, até `--maximo` novos.
`--medir` só mede o tamanho das chamadas, sem chamar o modelo. `--rotulo` grava em arquivos
separados, para comparar modelos sobre a mesma amostra. Pula o que já foi feito. Grava só em
arquivo local (`analises.json` e `relatorio_analises.md`, na pasta dos dados).
"""

import argparse
import os
import re
from collections.abc import Sequence

from agente import analise
from agente.politica import VERSAO as VERSAO_DA_POLITICA
from agente.provedores import FalhaDoModelo, LimiteAtingido, SemChave, estimar_tokens
from agente.ritmo import CotaDoScript, Ritmo
from agente.roteador import ESCOLHAS, Roteador
from repositories import uso_do_modelo
from repositories.andamento_json import Andamento
from repositories.armazenamento import pasta_da_ia
from repositories.politica_json import ArquivoDaPolitica
from scripts.planejar_dia import descrever, planejar_sem_parar
from services import relatorio_analises
from services.analises import Analises, Contexto, amostra, fatos_do_caso, montar_contexto
from services.analises_na_tela import AnalisesNaTela
from services.fila import Excecao, dependem_de_pessoa, montar_fila
from services.pedidos import carregar
from services.politica import ORIGEM
from services.premissas import COTA_DO_GROQ
from services.regras import carregar_regras
from utils.ambiente import carregar_env

ESFORCO = "medium"
SAIDA_ESTIMADA = 800  # tokens por caso, com o raciocínio; a medida real vem no relatório
FOLGA_DE_ESPERAS = 20  # tentativas que o limite por minuto pode consumir sem resposta
FALHAS_SEGUIDAS = 5  # uma falha isolada não para o lote; várias em seguida, sim


def medir(casos: Sequence[Excecao], contexto: Contexto) -> list[str]:
    """Estima se o lote cabe na cota do dia do Groq, sem chamar o modelo."""
    entradas = [estimar_tokens(*analise.montar_pedido(e, fatos_do_caso(e, contexto), contexto.operacao)) for e in casos]
    if not entradas:
        return ["Nada pendente para medir."]
    # Opções quase empatadas pedem uma consulta: mais uma chamada, com a entrada de novo.
    com_consulta = [n for n, e in zip(entradas, casos, strict=True) if analise.opcoes_proximas(e)]
    previstas = len(entradas) + len(com_consulta)
    total = sum(entradas) + sum(com_consulta) + SAIDA_ESTIMADA * previstas
    chamadas, tokens = uso_do_modelo.ler_hoje()
    cabe = total + tokens <= COTA_DO_GROQ["tokens_por_dia"] and previstas + chamadas <= COTA_DO_GROQ["chamadas_por_dia"]
    return [
        f"{len(entradas)} casos pendentes. Entrada por caso: média {sum(entradas) // len(entradas)}, "
        f"máxima {max(entradas)} tokens (estimativa a 4 caracteres por token).",
        f"Total estimado: {total} tokens, com {SAIDA_ESTIMADA} de saída por chamada, em ao menos {previstas} chamadas "
        f"(até {len(entradas) * analise.MAXIMO_DE_CHAMADAS}, se a IA consultar mais dados ou precisar corrigir).",
        f"Cota grátis: {COTA_DO_GROQ['tokens_por_dia']} tokens e {COTA_DO_GROQ['chamadas_por_dia']} chamadas por "
        f"dia; a aplicação já usou hoje {tokens} e {chamadas}. {'Cabe' if cabe else 'Não cabe'} num dia.",
        f"Pelo limite de {COTA_DO_GROQ['tokens_por_minuto']} tokens por minuto, leva uns "
        f"{total // COTA_DO_GROQ['tokens_por_minuto'] + 1} minutos.",
    ]


def escolher(
    fila: Sequence[Excecao], maximo: int, contexto: Contexto, analises: Analises, hoje: bool, reprovadas: bool = False
) -> list[Excecao]:
    """O que falta analisar: na amostra de `maximo`, ou os `maximo` próximos da lista de hoje."""
    if not hoje:
        return analises.pendentes(amostra(fila, maximo, contexto), contexto, reprovadas)
    lista = dependem_de_pessoa(AnalisesNaTela().aplicar(tuple(fila), contexto.regras))  # a de /api/pendencias
    return analises.pendentes(lista, contexto, reprovadas)[: max(0, maximo)]


def motivo_da_parada(erro: Exception) -> str:
    """O texto para o terminal. Nunca leva dado do caso."""
    if not isinstance(erro, LimiteAtingido):
        return type(erro).__name__
    if erro.diario:
        return "a cota do dia acabou"
    if erro.esperar_segundos is None:
        return "o provedor recusou por limite, sem dizer quanto esperar"
    return f"o provedor pediu {erro.esperar_segundos} segundos de espera"


def analisar_lote(
    casos: Sequence[Excecao],
    analises: Analises,
    contexto: Contexto,
    conversar: Ritmo,
    detalhar: bool = True,
    andamento: Andamento | None = None,
) -> tuple[int, Exception | None]:
    """Quantos foram analisados e o erro que parou o lote: o primeiro que atingiria os demais.

    Sem `detalhar`, o terminal mostra só a contagem, de dez em dez: o log do GitHub é público.
    """
    feitos, parada = 0, None
    falhas, ultima_falha = 0, None
    andamento = andamento or Andamento()
    for posicao, excecao in enumerate(casos, start=1):
        try:
            with andamento.marcado(excecao.pedido.order_id):
                guardada = analises.analisar(excecao, contexto, conversar, 60)
        except (CotaDoScript, LimiteAtingido) as erro:
            analises.registrar_falha(excecao, contexto, "cota", type(erro).__name__)
            parada = erro
            break
        except (FalhaDoModelo, SemChave) as erro:
            analises.registrar_falha(excecao, contexto, "falha", type(erro).__name__)
            falhas, ultima_falha = falhas + 1, erro
            if isinstance(erro, SemChave) or falhas >= FALHAS_SEGUIDAS:
                parada = erro
                break
            continue
        falhas, ultima_falha = 0, None
        feitos += 1
        if detalhar:
            decisao = "reprovada" if guardada["reprovada"] else f"{guardada['acao']}, confiança {guardada['confianca']}"
            print(f"{posicao}/{len(casos)}: {decisao} ({guardada['provedor']})", flush=True)
        elif feitos % 10 == 0:
            print(f"{feitos} analisados.", flush=True)
    andamento.encerrar()
    parada = parada or ultima_falha  # terminou em falha: a execução não passa por boa
    if parada is not None:
        print(f"Parou antes do fim: {motivo_da_parada(parada)}.", flush=True)
    return feitos, parada


def main() -> None:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--maximo", type=int, default=50, help="tamanho da amostra, ou novos casos com --hoje")
    argumentos.add_argument("--hoje", action="store_true", help="analisa a lista de hoje, não a amostra")
    argumentos.add_argument(
        "--refazer-reprovadas", action="store_true", help="analisa de novo o que a conferência reprovou"
    )
    argumentos.add_argument("--provedor", choices=ESCOLHAS, help="vale mais que LLM_PROVEDOR")
    argumentos.add_argument("--rotulo", default="", help="sufixo dos arquivos, para comparar modelos")
    argumentos.add_argument("--medir", action="store_true", help="só estima o tamanho, sem chamar o modelo")
    opcoes = argumentos.parse_args()
    if not re.fullmatch(r"[\w-]*", opcoes.rotulo):
        argumentos.error("o rótulo aceita só letras, números, _ e -")

    carregar_env()
    for nome in ("BLOB_STORE_ID", "BLOB_READ_WRITE_TOKEN"):
        os.environ.pop(nome, None)
    pedidos, rotas = carregar()
    fila = tuple(montar_fila(pedidos))
    politica = ArquivoDaPolitica(VERSAO_DA_POLITICA).ultima()
    contexto = montar_contexto(fila, carregar_regras(), rotas=rotas, politica=politica)
    analises = Analises(opcoes.rotulo)
    pendentes = escolher(fila, opcoes.maximo, contexto, analises, opcoes.hoje, opcoes.refazer_reprovadas)

    print("\n".join(medir(pendentes, contexto)))
    if opcoes.medir:
        return
    if contexto.regras.problema:
        print(f"Regras inválidas, tudo vai para uma pessoa: {contexto.regras.problema}")
    roteador = Roteador(opcoes.provedor, esforco=ESFORCO)
    ritmo = Ritmo(maximo_de_chamadas=len(pendentes) * analise.MAXIMO_DE_CHAMADAS + FOLGA_DE_ESPERAS, conversar=roteador)

    feitos, _ = analisar_lote(pendentes, analises, contexto, ritmo)

    # Com rótulo é comparação de modelos: o site não lê, então não há o que registrar.
    todas = analises.fechar(fila, contexto, registrar_envios=not opcoes.rotulo)
    fechadas = [(e, final) for e, final in todas if final.get("origem") != ORIGEM]  # o relatório é das individuais
    falhas = len(analises.falhas())
    sufixo = f"_{opcoes.rotulo}" if opcoes.rotulo else ""
    relatorio = pasta_da_ia() / f"relatorio_analises{sufixo}.md"
    relatorio.write_text(relatorio_analises.montar(fechadas, falhas), encoding="utf-8")
    print(f"\n{feitos} analisados agora.")
    print("\n".join(relatorio_analises.resumir(fechadas, falhas)))
    # Com rótulo é comparação de modelos: o plano do site não muda.
    feito = None if opcoes.rotulo else planejar_sem_parar(roteador, no_blob=False, detalhar=True)
    if feito:
        print("\n".join(descrever(feito)))
    print(ritmo.relatorio())
    print(f"Relatório: {relatorio.resolve()}")


if __name__ == "__main__":
    main()
