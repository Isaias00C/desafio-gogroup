"""Barra chaves e dados do desafio antes que cheguem ao repositório, que é público.

Olha o que está no índice do Git: no CI, tudo o que foi enviado; no pre-commit, o que vai
entrar no commit. Mostra só o arquivo e a linha, nunca o conteúdo encontrado.
"""

import re
import subprocess
import sys

ARQUIVOS_PROIBIDOS = {
    "pasta com os dados do desafio": r"(^|/)dados/",
    "enunciado do desafio": r"(^|/)(enunciado[^/]*|desafio[^/]*\.pdf)$",
    "notebook, que guarda dados do desafio nas saídas": r"\.ipynb$",
    "planilha ou arquivo de dados": r"\.(csv|tsv|xlsx?|parquet|sqlite3?|db)$",
    "investigações da IA, com dados de pedidos": r"(^|/)investigacoes\.json$",
    "e-mails do agente, com dados de pedidos": r"(^|/)execucoes\.json$",
    "arquivo de ambiente, com chaves": r"(^|/)\.env(?!\.example$)(\.[^/]*)?$",
    "chave privada": r"\.(pem|key|p12|pfx)$",
}

CONTEUDOS_PROIBIDOS = {
    "chave do Groq": r"gsk_[A-Za-z0-9]{20,}",
    "token do Vercel Blob": r"vercel_blob_rw_[A-Za-z0-9]{10,}_[A-Za-z0-9]{10,}",
    "token do GitHub": r"(gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})",
    "chave de API": r"sk-[A-Za-z0-9_-]{30,}",
    "chave privada": r"BEGIN [A-Z ]*PRIVATE KEY",
    # Os testes usam códigos inventados, como GC0000001, que não batem com estes.
    "código de pedido real": r"\bG[A-Z]7[0-9]{6}\b",
    "código de cliente real": r"\bCL3[0-9]{5}\b",
}


def git(*argumentos: str) -> str:
    resultado = subprocess.run(["git", *argumentos], capture_output=True, encoding="utf-8", errors="replace")
    # git grep sai com 1 quando não encontra nada.
    if resultado.returncode > (1 if argumentos[0] == "grep" else 0):
        sys.exit(f"Falha ao executar git {argumentos[0]}: {resultado.stderr.strip()}")
    return resultado.stdout


def arquivos_proibidos() -> list[str]:
    nomes = git("ls-files", "-z", "--full-name", ":/").split("\0")
    return [
        f"{nome}: {motivo}"
        for nome in nomes
        for motivo, padrao in ARQUIVOS_PROIBIDOS.items()
        if nome and re.search(padrao, nome, re.IGNORECASE)
    ]


def conteudos_proibidos() -> list[str]:
    achados = []
    for motivo, padrao in CONTEUDOS_PROIBIDOS.items():
        for linha in git("grep", "--cached", "-I", "-n", "-z", "--full-name", "-E", "-e", padrao, "--", ":/").splitlines():
            partes = linha.split("\0")
            if len(partes) >= 3:
                achados.append(f"{partes[0]}:{partes[1]}: {motivo}")
    return achados


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    problemas = arquivos_proibidos() + conteudos_proibidos()
    if problemas:
        print("Isto não pode ir para o repositório público:")
        print("\n".join(f"- {problema}" for problema in problemas))
        sys.exit(1)
    print("Nenhuma chave nem dado do desafio encontrado.")
