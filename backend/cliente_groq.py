"""Chamada à API do Groq, compatível com a da OpenAI. Nada aqui conhece o negócio."""

import json
import logging
import os
import urllib.error
import urllib.request

URL = "https://api.groq.com/openai/v1/chat/completions"
MODELO_PADRAO = "openai/gpt-oss-120b"

registro = logging.getLogger(__name__)


class SemChave(Exception):
    """GROQ_API_KEY não está configurada."""


class LimiteAtingido(Exception):
    """O Groq respondeu 429."""

    def __init__(self, esperar_segundos: int | None):
        super().__init__("Limite do Groq atingido")
        self.esperar_segundos = esperar_segundos


class FalhaDoGroq(Exception):
    """Rede, tempo esgotado, chave recusada ou erro do serviço."""


class ChamadaInvalida(Exception):
    """O modelo gerou uma chamada de ferramenta que o Groq recusou."""


def modelo_atual() -> str:
    return os.environ.get("GROQ_MODELO") or MODELO_PADRAO


def tem_chave() -> bool:
    return bool(os.environ.get("GROQ_API_KEY"))


def conversar(mensagens: list[dict], ferramentas: list[dict], escolha: str | dict, tempo_limite: float) -> dict:
    """Devolve a resposta completa do Groq, já convertida de JSON."""
    chave = os.environ.get("GROQ_API_KEY")
    if not chave:
        raise SemChave
    corpo = {
        "model": modelo_atual(),
        "messages": mensagens,
        "tools": ferramentas,
        "tool_choice": escolha,
        "temperature": 0.3,
        "reasoning_effort": "medium",
        "max_completion_tokens": 2500,
    }
    pedido = urllib.request.Request(
        URL,
        json.dumps(corpo, ensure_ascii=False).encode(),
        {
            "Authorization": f"Bearer {chave}",
            "Content-Type": "application/json",
            # O Groq bloqueia o identificador padrão do urllib.
            "User-Agent": "operacoes-backend/1.0",
        },
    )
    try:
        with urllib.request.urlopen(pedido, timeout=tempo_limite) as resposta:
            return json.load(resposta)
    except urllib.error.HTTPError as erro:
        raise _traduzir(erro) from None
    except (OSError, ValueError) as erro:
        registro.warning("Groq sem resposta válida: %s", type(erro).__name__)
        raise FalhaDoGroq from None


def _traduzir(erro: urllib.error.HTTPError) -> Exception:
    if erro.code == 429:
        return LimiteAtingido(_segundos(erro.headers.get("retry-after")))
    codigo = _codigo_do_erro(erro)
    registro.warning("Groq respondeu %s (%s)", erro.code, codigo)
    if erro.code == 400 and codigo in ("tool_use_failed", "json_validate_failed"):
        return ChamadaInvalida()
    return FalhaDoGroq()


def _codigo_do_erro(erro: urllib.error.HTTPError) -> str:
    """Só o código: a mensagem do serviço não vai para o log nem para a tela."""
    try:
        return str(json.load(erro)["error"].get("code"))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return "sem código"


def _segundos(cabecalho: str | None) -> int | None:
    try:
        return max(1, int(float(cabecalho or "") + 0.999))
    except ValueError:
        return None
