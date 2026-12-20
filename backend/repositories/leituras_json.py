"""O arquivo `leituras_ia.json`, com as leituras da IA para o catálogo."""

import json
from pathlib import Path

ARQUIVO = Path(__file__).resolve().parent / "gerado_ia" / "leituras_ia.json"


def ler_arquivo(caminho: Path = ARQUIVO) -> dict[str, dict]:
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))["leituras"]
    except (OSError, ValueError, KeyError):
        return {}


def gravar(guardadas: dict[str, dict]) -> None:
    conteudo = json.dumps({"leituras": guardadas}, ensure_ascii=False, indent=1, sort_keys=True)
    ARQUIVO.write_text(conteudo + "\n", encoding="utf-8", newline="\n")
