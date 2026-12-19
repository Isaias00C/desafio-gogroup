"""Chamadas ao Groq em lote, dentro dos limites da conta. Só os scripts usam."""

import json
import time

from agente import cliente_groq
from agente.cliente_groq import LimiteAtingido

TOKENS_POR_MINUTO = 8000
MAIOR_ESPERA = 120  # acima disso, o limite que acabou é o do dia


class CotaDoScript(Exception):
    """O script chegou ao número de chamadas que podia gastar."""


class Ritmo:
    """Mesma assinatura de `cliente_groq.conversar`, esperando o que for preciso."""

    def __init__(self, maximo_de_chamadas: int):
        self.maximo = maximo_de_chamadas
        self.chamadas = 0
        self.tokens_de_entrada = 0
        self.tokens_de_saida = 0
        self._no_minuto: list[tuple[float, int]] = []

    def __call__(self, mensagens: list[dict], ferramentas: list[dict], escolha: str | dict, tempo_limite: float) -> dict:
        estimativa = len(json.dumps([mensagens, ferramentas], ensure_ascii=False)) // 4 + 800
        while True:
            if self.chamadas >= self.maximo:
                raise CotaDoScript
            self._esperar(estimativa)
            self.chamadas += 1
            try:
                resposta = cliente_groq.conversar(mensagens, ferramentas, escolha, min(tempo_limite, 60))
            except LimiteAtingido as limite:
                if limite.esperar_segundos is None or limite.esperar_segundos > MAIOR_ESPERA:
                    raise
                time.sleep(limite.esperar_segundos)
                continue
            uso = resposta.get("usage") or {}
            self.tokens_de_entrada += uso.get("prompt_tokens", 0)
            self.tokens_de_saida += uso.get("completion_tokens", 0)
            self._no_minuto.append((time.monotonic(), uso.get("total_tokens", estimativa)))
            return resposta

    def _esperar(self, estimativa: int) -> None:
        while True:
            agora = time.monotonic()
            self._no_minuto = [(quando, n) for quando, n in self._no_minuto if agora - quando < 60]
            if not self._no_minuto or sum(n for _, n in self._no_minuto) + estimativa <= TOKENS_POR_MINUTO:
                return
            time.sleep(max(0.5, 60 - (agora - self._no_minuto[0][0])))

    def relatorio(self) -> str:
        total = self.tokens_de_entrada + self.tokens_de_saida
        return (
            f"{self.chamadas} chamadas, {total} tokens "
            f"({self.tokens_de_entrada} de entrada, {self.tokens_de_saida} de saída)"
        )
