"""A IA escreve a política da operação. Uso: uv run python -m scripts.escrever_politica [--blob] [--de-novo] [--medir] [--tipo T ...]

Vão para o modelo só totais por grupo. Se nada mudou desde a última política, não chama o modelo; `--de-novo` força.
`--tipo` reescreve só esses problemas e mantém as outras diretrizes. `--medir` só mostra o placar da política guardada. Depende das causas de `investigar_padroes`.
"""

import argparse
import os
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from agente import padroes as agente_padroes
from agente import politica as agente_politica
from agente.analise import fatos
from agente.laco import Conversar
from agente.provedores import FalhaDoModelo
from agente.ritmo import Ritmo
from agente.roteador import ESCOLHAS, Medidor, Roteador
from repositories.armazenamento import pasta_da_ia
from repositories.padroes_json import ArquivoDePadroes
from repositories.politica_json import ArquivoDaPolitica
from services import placar
from services import politica as servico_politica
from services.fila import montar_fila
from services.pedidos import carregar
from utils.ambiente import carregar_env
from utils.formato import reais
from utils.rotulos import TIPOS

CONVERSAS_JUNTAS = 8
NOMES = {"regra": "Regra sem cuidados", "regra_com_cuidados": "Regra com os cuidados de hoje", "ia": "Política da IA"}


def escrever(
    conversar: Conversar, no_blob: bool, de_novo: bool = False, detalhar: bool = False, so_tipos: Sequence[str] = ()
) -> dict | None:
    """Escreve e grava a política para a fila de agora. None se a guardada ainda vale.

    `so_tipos` só serve com as mesmas causas: as outras diretrizes ficam como estão.
    """
    pedidos, rotas = carregar()
    fila = montar_fila(pedidos)
    causas = (ArquivoDePadroes(agente_padroes.VERSAO, no_blob).ultima() or {}).get("padroes") or []
    arquivo = ArquivoDaPolitica(agente_politica.VERSAO, no_blob)
    entrada, anterior = agente_politica.assinatura(fila, causas, rotas), arquivo.ultima()
    if not de_novo and not so_tipos and anterior and anterior.get("assinatura") == entrada and not (
        anterior["sem_diretriz"] or anterior.get("mantidas")
    ):
        return None
    base, tipos = agente_politica.nova_base(causas, rotas), agente_politica.por_tipo(fila, causas)
    todos = {codigo: casos for grupos in tipos.values() for codigo, casos in grupos.items()}
    mantidas: dict = {}
    if so_tipos:
        if not anterior or anterior["causas"] != base["causas"]:
            raise SystemExit("As causas mudaram: escreva a política inteira.")
        mantidas = {g: d for g, d in anterior["diretrizes"].items() if g.split("|", 1)[0] not in so_tipos}
        tipos = {tipo: grupos for tipo, grupos in tipos.items() if tipo in so_tipos}

    def um_tipo(item: tuple[str, dict]) -> tuple[str, dict, dict, dict]:
        tipo, grupos = item
        medidor = Medidor(conversar)
        ritmo = Ritmo(agente_politica.MAXIMO_DE_CHAMADAS + 4, medidor)
        try:
            aceitas, como_foi = agente_politica.escrever(tipo, grupos, base, ritmo)
        except FalhaDoModelo:  # um tipo que falha não leva os outros: os casos dele aguardam
            aceitas, como_foi = {}, {"simulacoes": 0, "recusas": [], "sem_diretriz": list(grupos), "questionados": 0}
        return tipo, aceitas, como_foi, medidor.registro()

    # No Groq grátis, o limite por minuto pede uma conversa por vez.
    ao_mesmo_tempo = CONVERSAS_JUNTAS if getattr(conversar, "ativo", "groq") == "anthropic" else 1
    diretrizes, simulacoes, recusas, faltam, usos = mantidas, 0, 0, [], []
    with ThreadPoolExecutor(ao_mesmo_tempo) as executor:
        for tipo, aceitas, como_foi, uso in executor.map(um_tipo, tipos.items()):
            diretrizes |= aceitas
            simulacoes, recusas = simulacoes + como_foi["simulacoes"], recusas + len(como_foi["recusas"])
            faltam += como_foi["sem_diretriz"]
            usos.append(uso)
            if detalhar:
                print(f"{tipo}: {len(aceitas)} de {len(tipos[tipo])} grupos, {como_foi['simulacoes']} simulações", flush=True)
                for recusa in como_foi["recusas"]:
                    print(f"  recusado: {recusa}", flush=True)
    # O que a IA não conseguiu refazer (modelo fora do ar, texto recusado) segue a diretriz anterior, se ainda servir.
    antigas = {g: anterior["diretrizes"][g] for g in faltam if anterior and g in anterior["diretrizes"]}
    antigas = {g: d for g, d in antigas.items() if not servico_politica.conferir(d, todos[g], base, fatos)}
    diretrizes |= antigas
    faltam = [g for g in faltam if g not in antigas]
    if so_tipos:  # o gasto e as simulações das que ficaram continuam na conta
        usos.append(anterior)
        simulacoes, recusas = simulacoes + anterior["simulacoes"], recusas + anterior["recusas"]
        faltam += [g for g in anterior["sem_diretriz"] if g.split("|", 1)[0] not in so_tipos]
    nova = {
        **{campo: usos[0][campo] for campo in ("provedor", "modelo")},
        "tokens": {lado: sum(u["tokens"][lado] for u in usos) for lado in ("entrada", "saida")},
        "custo_usd": round(sum(u["custo_usd"] for u in usos), 6),
        **base, "diretrizes": diretrizes, "simulacoes": simulacoes, "recusas": recusas,
        "sem_diretriz": faltam, "mantidas": sorted(antigas), "assinatura": entrada,
        "feito_em": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    arquivo.registrar(nova)
    return nova


def descrever(politica: dict) -> list[str]:
    """Para o terminal local: só totais."""
    medida = placar.comparar(montar_fila(carregar()[0]), politica)
    linhas = [
        f"Política: {len(politica['diretrizes'])} diretrizes, {medida['cobertos']} de {medida['total']} casos cobertos, "
        f"{medida['acoes_diferentes']} com ação diferente da regra, {medida['com_cuidado']} com cuidado. "
        f"US$ {politica['custo_usd']:.4f}."
    ]
    for faixa in medida["faixas"]:
        lados = "; ".join(f"{rotulo}: {reais(faixa[nome])}" for nome, rotulo in NOMES.items())
        linhas.append(f"- repetindo {faixa['chance']:.0%}: {lados}")
    for nome, chance in medida["ganha_a_partir_de"].items():
        linhas.append(f"- contra '{NOMES[nome]}', a IA ganha " + ("em nenhuma chance" if chance is None else f"a partir de {chance:.1%}"))
    linhas.append("- casos que ainda podem repetir o erro: " + ", ".join(
        f"{NOMES[n]} {q}" for n, q in medida["sujeitos_a_repetir"].items()
    ))
    return linhas


def main() -> None:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--blob", action="store_true", help="grava no Vercel Blob, como o site publicado lê")
    argumentos.add_argument("--de-novo", action="store_true", help="escreve outra mesmo sem nada ter mudado")
    argumentos.add_argument("--medir", action="store_true", help="só o placar da política guardada, sem chamar o modelo")
    argumentos.add_argument("--tipo", nargs="*", default=[], choices=TIPOS, help="só estes problemas")
    argumentos.add_argument("--provedor", choices=ESCOLHAS, help="vale mais que LLM_PROVEDOR")
    opcoes = argumentos.parse_args()
    carregar_env()
    if not opcoes.blob:  # lê e grava no mesmo lugar
        for nome in ("BLOB_STORE_ID", "BLOB_READ_WRITE_TOKEN"):
            os.environ.pop(nome, None)
    pasta_da_ia().mkdir(parents=True, exist_ok=True)
    if not opcoes.medir:
        feita = escrever(Roteador(opcoes.provedor), opcoes.blob, opcoes.de_novo, True, opcoes.tipo)
        if feita is None:
            print("Nada mudou: vale a política que já existe.")
    guardada = ArquivoDaPolitica(agente_politica.VERSAO, opcoes.blob).ultima()
    print("Ainda não há política." if guardada is None else "\n".join(descrever(guardada)))


if __name__ == "__main__":
    main()
