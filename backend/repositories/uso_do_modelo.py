"""Quanto do plano grátis do Groq a aplicação já usou hoje, em `uso_do_modelo.json`, só local."""

import json
import logging
import os
from datetime import UTC, datetime

from repositories.armazenamento import pasta_da_ia

ARQUIVO = "uso_do_modelo.json"

registro = logging.getLogger(__name__)


def _hoje() -> str:
    return datetime.now(UTC).date().isoformat()


def ler_hoje() -> tuple[int, int]:
    """(chamadas, tokens) feitos hoje no Groq. Zero se não houver registro."""
    try:
        dia = json.loads((pasta_da_ia() / ARQUIVO).read_text(encoding="utf-8"))[_hoje()]
        return int(dia["chamadas"]), int(dia["tokens"])
    except (OSError, ValueError, KeyError, TypeError):
        return 0, 0


def somar(tokens: int) -> None:
    """Mais uma chamada. Sem conseguir gravar, segue: o Groq também avisa quando acaba."""
    chamadas, usados = ler_hoje()
    caminho = pasta_da_ia() / ARQUIVO
    temporario = caminho.with_suffix(f".{os.getpid()}.tmp")
    try:
        temporario.write_text(
            json.dumps({_hoje(): {"chamadas": chamadas + 1, "tokens": usados + tokens}}), encoding="utf-8"
        )
        temporario.replace(caminho)
    except OSError as erro:
        registro.warning("Uso do Groq não gravado: %s", type(erro).__name__)
