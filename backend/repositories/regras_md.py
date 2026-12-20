"""O arquivo `agente/docs/regras-do-agente.md`. Fica dentro de `backend/` para ir junto na publicação."""

from pathlib import Path

from repositories.armazenamento import PASTA_BACKEND

ARQUIVO = PASTA_BACKEND / "agente" / "docs" / "regras-do-agente.md"


def ler_texto(caminho: Path | None = None) -> str | None:
    """None quando o arquivo não existe ou não pode ser lido."""
    try:
        return (caminho or ARQUIVO).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return None
