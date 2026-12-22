"""A análise de um caso na hora, pedida na tela: o mesmo agente da rodada, contando cada passo enquanto trabalha.

Não grava e não muda a fila: quem decide é a rodada diária, que é a única a escrever `analises.json`. A decisão
passa pela mesma conferência e pelas mesmas travas, para mostrar o que aconteceria com ela.
"""

import json
import logging
import queue
import threading
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime

from agente import analise
from agente.laco import Conversar
from agente.provedores import FalhaDoModelo, LimiteAtingido, SemChave, tem_chave
from agente.roteador import Roteador
from agente.validacao import ler_argumentos
from services import analises_na_tela
from services.analises import Contexto, decidir, desfecho
from services.fila import Excecao
from services.premissas import TETO_AO_VIVO_USD

TEMPO_TOTAL = 55.0  # segundos, somando todas as chamadas
CONSULTAS = {
    "consultar_transportadora": "Consultou a rota da transportadora e as alternativas",
    "buscar_casos_parecidos": "Buscou casos parecidos",
    "investigar_causa": "Investigou a causa provável",
}
OCUPADO = "O serviço de IA está ocupado. Tente de novo daqui a pouco."
FALHOU = "A IA não conseguiu terminar a análise. Tente de novo daqui a pouco."

registro = logging.getLogger(__name__)


def provedor() -> str | None:
    """Só o Claude: uma análise passa dos tokens por minuto do Groq grátis, e gastaria a cota do dia da rodada."""
    return "anthropic" if tem_chave("anthropic") else None


class _Narrador:
    """Repassa as chamadas ao modelo e conta o que ele fez em cada uma. Não muda nada do que vai ou volta."""

    def __init__(self, conversar: Conversar, contar: Callable[[str], None]) -> None:
        self._conversar, self._contar = conversar, contar
        self._limite = time.monotonic() + TEMPO_TOTAL
        self._registrou = False

    def __call__(self, mensagens: list[dict], ferramentas: list[dict], escolha: str | dict, tempo_limite: float) -> dict:
        restante = self._limite - time.monotonic()
        if restante <= 1:
            raise FalhaDoModelo
        if self._registrou:
            self._contar("O código recusou a resposta. A IA está corrigindo")
        resposta = self._conversar(mensagens, ferramentas, escolha, min(tempo_limite, restante))
        for chamada in resposta["choices"][0]["message"].get("tool_calls") or []:
            if chamada["function"]["name"] == analise.NOME:
                self._registrou = True
                self._contar("Escolheu a ação e escreveu a mensagem")
                continue
            pedidas = (ler_argumentos(chamada["function"].get("arguments")) or {}).get("consultas")
            for nome in dict.fromkeys(map(str, pedidas)) if isinstance(pedidas, list) else ():
                if nome in CONSULTAS:
                    self._contar(CONSULTAS[nome])
        return resposta


def narrar(
    excecao: Excecao, acao_em_vigor: str, contexto: Contexto, gasto_do_dia: float, conversar: Conversar | None = None
) -> Iterator[str]:
    """Uma linha JSON por acontecimento: `passo`, e no fim `resultado` ou `erro`."""
    fila: queue.Queue[dict | None] = queue.Queue()

    def contar(texto: str) -> None:
        fila.put({"evento": "passo", "texto": texto})

    def trabalhar() -> None:
        try:
            fila.put(_analisar(excecao, acao_em_vigor, contexto, gasto_do_dia, conversar, contar))
        except LimiteAtingido:
            fila.put({"evento": "erro", "texto": OCUPADO})
        except Exception as erro:  # a linha do erro é a última chance de avisar a tela
            if not isinstance(erro, (FalhaDoModelo, SemChave)):
                registro.error("A análise ao vivo falhou: %s", type(erro).__name__)
            fila.put({"evento": "erro", "texto": FALHOU})
        finally:
            fila.put(None)

    threading.Thread(target=trabalhar, daemon=True).start()
    while (linha := fila.get()) is not None:
        yield json.dumps(linha, ensure_ascii=False) + "\n"


def _analisar(
    excecao: Excecao, acao_em_vigor: str, contexto: Contexto, gasto_do_dia: float, conversar: Conversar | None,
    contar: Callable[[str], None],
) -> dict:
    inicio = time.monotonic()
    contar("Recebeu os fatos do pedido e as opções, com os custos já calculados")
    modelo = conversar or Roteador(provedor(), teto_usd=TETO_AO_VIVO_USD)
    decisao = decidir(excecao, contexto, _Narrador(modelo, contar), TEMPO_TOTAL)
    decisao["feito_em"] = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    final = {**decisao, **desfecho(excecao, decisao, contexto, gasto_do_dia)}
    contar("O código conferiu a resposta e aplicou as travas")
    return {
        "evento": "resultado",
        "analise": analises_na_tela.sem_gravar(excecao, final),
        "mesma_acao": final["acao"] == acao_em_vigor if final["acao"] else None,
        "segundos": round(time.monotonic() - inicio, 1),
        "tokens": sum(decisao["tokens"].values()),
        "custo_usd": decisao["custo_usd"],
    }
