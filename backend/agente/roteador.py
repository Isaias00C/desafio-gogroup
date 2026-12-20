"""Qual provedor atende cada chamada: Groq até a cota do dia acabar, depois Anthropic até o teto.

Limite por minuto não troca de provedor: espera, porque trocar gasta dinheiro.
"""

import logging
import math
import os
from collections.abc import Callable

from agente import provedores
from agente.provedores import ChamadaInvalida, LimiteAtingido
from repositories import uso_do_modelo
from services import premissas

ESCOLHAS = ("auto", *provedores.PROVEDORES)

registro = logging.getLogger(__name__)


class TetoDeGasto(LimiteAtingido):
    """A próxima chamada à Anthropic poderia passar do teto desta execução."""

    def __init__(self) -> None:
        super().__init__(None, diario=True)


def ler_provedor() -> str:
    """LLM_PROVEDOR. Na dúvida, só o Groq, que não gasta dinheiro."""
    valor = (os.environ.get("LLM_PROVEDOR") or "auto").strip().lower()
    if valor not in ESCOLHAS:
        registro.warning("LLM_PROVEDOR inválido: vale groq")
        return "groq"
    return valor


def ler_teto() -> float:
    """ANTHROPIC_TETO_USD. Valor ilegível ou negativo não deixa gastar nada."""
    valor = os.environ.get("ANTHROPIC_TETO_USD")
    if not valor:
        return premissas.TETO_ANTHROPIC_USD
    try:
        teto = float(valor.replace(",", "."))
    except ValueError:
        teto = math.nan
    if not 0 <= teto < math.inf:
        registro.warning("ANTHROPIC_TETO_USD inválido: nada será gasto na Anthropic")
        return 0.0
    return teto


def custo_usd(modelo: str, entrada: int, saida: int) -> float:
    preco_entrada, preco_saida = premissas.PRECOS_POR_MILHAO.get(modelo, premissas.PRECO_DE_MODELO_DESCONHECIDO)
    return (entrada * preco_entrada + saida * preco_saida) / 1_000_000


class Roteador:
    """Mesma assinatura das funções de `provedores`, sem o esforço, que fica fixo aqui."""

    def __init__(self, provedor: str | None = None, teto_usd: float | None = None, esforco: str = "medium"):
        self.escolha = provedor or ler_provedor()
        self.ativo = "anthropic" if self.escolha == "anthropic" else "groq"
        self.teto_usd = ler_teto() if teto_usd is None else teto_usd
        self.esforco = esforco
        self.gasto_usd = 0.0

    def __call__(
        self, mensagens: list[dict], ferramentas: list[dict], escolha: str | dict, tempo_limite: float
    ) -> dict:
        chamada = (mensagens, ferramentas, escolha, tempo_limite)
        if self.ativo == "groq":
            try:
                return self._pelo_groq(chamada)
            except LimiteAtingido as limite:
                if not (limite.diario and self.escolha == "auto" and provedores.tem_chave("anthropic")):
                    raise
                self.ativo = "anthropic"
                registro.warning("A cota do dia do Groq acabou: daqui em diante, Anthropic.")
        return self._pela_anthropic(chamada)

    def _pelo_groq(self, chamada: tuple) -> dict:
        chamadas, tokens = uso_do_modelo.ler_hoje()
        cota = premissas.COTA_DO_GROQ
        estimativa = provedores.estimar_tokens(chamada[0], chamada[1])
        if chamadas >= cota["chamadas_por_dia"] or tokens + estimativa > cota["tokens_por_dia"]:
            raise LimiteAtingido(None, diario=True)
        try:
            resposta = provedores.conversar_groq(*chamada, esforco=self.esforco)
        except ChamadaInvalida:
            uso_do_modelo.somar(estimativa)
            raise
        uso_do_modelo.somar((resposta.get("usage") or {}).get("total_tokens", estimativa))
        return resposta

    def _pela_anthropic(self, chamada: tuple) -> dict:
        modelo = provedores.modelo_do("anthropic")
        # Antes de chamar, conta o pior caso: entrada a 3 caracteres por token e a saída toda.
        entrada = provedores.estimar_tokens(chamada[0], chamada[1]) * 4 // 3
        pior = custo_usd(modelo, entrada, provedores.MAXIMO_DE_SAIDA["anthropic"])
        if self.gasto_usd + pior > self.teto_usd:
            raise TetoDeGasto
        resposta = provedores.conversar_anthropic(*chamada, esforco=self.esforco)
        uso = resposta.get("usage") or {}
        self.gasto_usd += custo_usd(modelo, uso.get("prompt_tokens", 0), uso.get("completion_tokens", 0))
        return resposta


class Medidor:
    """Repassa as chamadas de um resultado e soma provedor, modelo, tokens e custo dele."""

    def __init__(self, conversar: Callable[..., dict]) -> None:
        self._conversar = conversar
        self.provedor: str | None = None
        self.modelo: str | None = None
        self.entrada = 0
        self.saida = 0
        self.custo_usd = 0.0

    def __call__(
        self, mensagens: list[dict], ferramentas: list[dict], escolha: str | dict, tempo_limite: float
    ) -> dict:
        resposta = self._conversar(mensagens, ferramentas, escolha, tempo_limite)
        uso = resposta.get("usage") or {}
        entrada, saida = uso.get("prompt_tokens", 0), uso.get("completion_tokens", 0)
        self.entrada += entrada
        self.saida += saida
        self.provedor = resposta.get("provedor", self.provedor)
        self.modelo = resposta.get("modelo", self.modelo)
        if self.provedor == "anthropic" and resposta.get("provedor") == "anthropic":
            self.custo_usd += custo_usd(self.modelo, entrada, saida)
        return resposta

    def registro(self) -> dict:
        """O que vai guardado junto do resultado. O Groq grátis custa zero."""
        return {
            "provedor": self.provedor or "groq",
            "modelo": self.modelo or provedores.modelo_do("groq"),
            "tokens": {"entrada": self.entrada, "saida": self.saida},
            "custo_usd": round(self.custo_usd, 6),
        }
