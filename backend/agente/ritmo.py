"""Chamadas em lote, dentro do limite por minuto do Groq. Só os scripts usam."""

import time
from collections.abc import Callable

from agente.provedores import MAIOR_ESPERA, LimiteAtingido, estimar_tokens
from agente.roteador import Roteador
from services.premissas import COTA_DO_GROQ

TOKENS_POR_MINUTO = COTA_DO_GROQ["tokens_por_minuto"]


class CotaDoScript(Exception):
    """O script chegou ao número de chamadas que podia gastar."""


class Ritmo:
    """Mesma assinatura de `Roteador`, esperando o que for preciso."""

    def __init__(self, maximo_de_chamadas: int, conversar: Callable[..., dict] | None = None):
        self.maximo = maximo_de_chamadas
        self._conversar = conversar or Roteador()
        self.chamadas = 0
        self.tokens_de_entrada = 0
        self.tokens_de_saida = 0
        self._no_minuto: list[tuple[float, int]] = []

    def __call__(self, mensagens: list[dict], ferramentas: list[dict], escolha: str | dict, tempo_limite: float) -> dict:
        estimativa = estimar_tokens(mensagens, ferramentas) + 800  # com folga para a saída
        while True:
            if self.chamadas >= self.maximo:
                raise CotaDoScript
            if getattr(self._conversar, "ativo", "groq") == "groq":  # o ritmo é o do plano grátis
                self._esperar(estimativa)
            self.chamadas += 1
            try:
                resposta = self._conversar(mensagens, ferramentas, escolha, min(tempo_limite, 60))
            except LimiteAtingido as limite:
                if limite.diario or limite.esperar_segundos is None or limite.esperar_segundos > MAIOR_ESPERA:
                    raise
                print(f"O provedor pediu {limite.esperar_segundos} segundos de espera.", flush=True)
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
        texto = (
            f"{self.chamadas} chamadas, {total} tokens "
            f"({self.tokens_de_entrada} de entrada, {self.tokens_de_saida} de saída)"
        )
        gasto = getattr(self._conversar, "gasto_usd", 0)
        return f"{texto}, US$ {gasto:.4f} na Anthropic" if gasto else texto
