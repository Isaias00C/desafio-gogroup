"""Variáveis de ambiente do projeto, com o backend/.env como complemento na máquina local."""

import os
from pathlib import Path

ARQUIVO = Path(__file__).resolve().parents[1] / ".env"


def carregar_env(arquivo: Path = ARQUIVO) -> None:
    """Lê linhas NOME=valor. Nunca sobrescreve o que já veio do ambiente."""
    try:
        linhas = arquivo.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return
    for linha in linhas:
        nome, separador, valor = linha.partition("=")
        nome, valor = nome.strip(), valor.strip().strip("\"'")
        if separador and valor and not nome.startswith("#"):
            os.environ.setdefault(nome, valor)
