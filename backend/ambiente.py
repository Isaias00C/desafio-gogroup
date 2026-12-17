"""Variáveis de ambiente do projeto, com o backend/.env como complemento na máquina local."""

import os
from pathlib import Path

ARQUIVO = Path(__file__).resolve().parent / ".env"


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


def inteiro(nome: str, padrao: int) -> int:
    """Número não negativo do ambiente; valor inválido vira o padrão."""
    try:
        valor = int(os.environ.get(nome, ""))
    except ValueError:
        return padrao
    return valor if valor >= 0 else padrao
