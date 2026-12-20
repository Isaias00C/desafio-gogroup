"""O arquivo `briefing_ia.json`, com a redação da IA para o briefing."""

import json
from pathlib import Path

ARQUIVO_IA = Path(__file__).resolve().parent / "gerado_ia" / "briefing_ia.json"


def ler_redacao(caminho: Path = ARQUIVO_IA) -> dict | None:
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def gravar_redacao(guardada: dict) -> None:
    conteudo = json.dumps(guardada, ensure_ascii=False, indent=1) + "\n"
    ARQUIVO_IA.write_text(conteudo, encoding="utf-8", newline="\n")
