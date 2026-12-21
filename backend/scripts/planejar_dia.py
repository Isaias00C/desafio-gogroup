"""O agente monta o plano do dia do time. Uso: uv run python -m scripts.planejar_dia [--blob] [--de-novo]

Vão para o modelo só totais por tipo de problema. Se a fila não mudou desde o último plano, não chama o
modelo; `--de-novo` força. A rodada diária faz isto antes das análises, para a ordem delas seguir o plano,
e depois, com o que sobrou para o time.
"""

import argparse
import os
from datetime import UTC, datetime

from agente import padroes as agente_padroes
from agente import plano as agente_plano
from agente.laco import Conversar, RespostaInvalida
from agente.ritmo import Ritmo
from agente.roteador import Medidor, Roteador
from repositories.armazenamento import pasta_da_ia
from repositories.padroes_json import ArquivoDePadroes
from repositories.plano_json import ArquivoDoPlano
from services import plano
from services.analises_na_tela import AnalisesNaTela
from services.fila import montar_fila
from services.pedidos import carregar
from services.regras import carregar_regras
from utils.ambiente import carregar_env
from utils.formato import reais


def planejar(conversar: Conversar, no_blob: bool, de_novo: bool = False) -> dict | None:
    """Monta e grava o plano para a fila de agora. None se já havia um para ela ou se não há o que repartir."""
    pedidos, _ = carregar()
    fila = AnalisesNaTela().aplicar(tuple(montar_fila(pedidos)), carregar_regras())  # a do site
    if not plano.vagas_livres(fila):
        return None
    causas = (ArquivoDePadroes(agente_padroes.VERSAO, no_blob).ultima() or {}).get("padroes") or []
    arquivo = ArquivoDoPlano(agente_plano.VERSAO, no_blob)
    entrada, anterior = agente_plano.assinatura(agente_plano.abertura(fila, causas)), arquivo.ultimo()
    if not de_novo and anterior and anterior.get("assinatura") == entrada:
        return None
    medidor = Medidor(conversar)
    novo = agente_plano.montar(fila, Ritmo(agente_plano.MAXIMO_DE_CHAMADAS + 4, medidor), causas)
    guardado = {
        **medidor.registro(), **novo, "medida": plano.medir(fila, novo["frentes"]), "assinatura": entrada,
        "feito_em": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    arquivo.registrar(guardado)
    return guardado


def planejar_sem_parar(conversar: Conversar, no_blob: bool, detalhar: bool = False) -> dict | None:
    """Para os lotes: uma falha aqui não os interrompe, e fica valendo o plano anterior ou a ordem padrão.

    Só no terminal local dá para `detalhar` por que o plano foi recusado: o log do GitHub é público.
    """
    try:
        feito = planejar(conversar, no_blob)
    except Exception as erro:
        motivo = f" ({erro})" if detalhar and isinstance(erro, RespostaInvalida) else ""
        print(f"O plano do dia falhou: {type(erro).__name__}{motivo}")
        return None
    if feito is not None:
        print("Plano do dia pronto.", flush=True)
    return feito


def descrever(guardado: dict) -> list[str]:
    """Para o terminal local: só totais."""
    medida = guardado["medida"]
    return [
        f"Plano do dia: {guardado['resumo']}",
        *(f"- {f['grupo']}: {f['vagas']} vagas. {f['motivo']}" for f in guardado["frentes"]),
        f"O dia do time recupera {reais(medida['plano']['recuperavel'])}; na ordem padrão, "
        f"{reais(medida['padrao']['recuperavel'])}. Distribuições testadas: {guardado['simulacoes']}.",
    ]


def main() -> None:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--blob", action="store_true", help="grava no Vercel Blob, como o site publicado lê")
    argumentos.add_argument("--de-novo", action="store_true", help="monta outro plano mesmo sem a fila ter mudado")
    opcoes = argumentos.parse_args()
    carregar_env()
    if not opcoes.blob:  # lê e grava no mesmo lugar
        for nome in ("BLOB_STORE_ID", "BLOB_READ_WRITE_TOKEN"):
            os.environ.pop(nome, None)
    pasta_da_ia().mkdir(parents=True, exist_ok=True)
    feito = planejar(Roteador(), opcoes.blob, opcoes.de_novo)
    print("A fila não mudou: vale o plano que já existe." if feito is None else "\n".join(descrever(feito)))


if __name__ == "__main__":
    main()
