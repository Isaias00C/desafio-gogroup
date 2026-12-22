"""Onde ficam os arquivos: uma pasta na máquina local, o Vercel Blob no site publicado."""

import csv
import io
import logging
import os
import time
from pathlib import Path

import httpx2
from vercel.blob import BlobError, BlobNotFoundError, BlobServiceNotAvailable, BlobServiceRateLimited, BlobUnknownError
from vercel.blob import sync as blob

PASTA_BACKEND = Path(__file__).resolve().parents[1]
PASTA_PADRAO = "../dados"

registro = logging.getLogger(__name__)

# Falhas que costumam passar sozinhas. As outras (token, loja suspensa, arquivo grande) não mudam ao tentar de novo.
PASSAGEIRAS = (BlobUnknownError, BlobServiceNotAvailable, BlobServiceRateLimited, httpx2.HTTPError)
ESPERAS_ENTRE_TENTATIVAS = (2.0, 5.0)  # segundos; uma tentativa a mais para cada espera
esperar = time.sleep


class ArquivoIndisponivel(Exception):
    """O arquivo não existe ou não pôde ser lido. O texto vai para a tela."""


def pasta_dos_dados() -> Path:
    """Caminho relativo conta a partir de backend/; absoluto vale como está."""
    return PASTA_BACKEND / (os.environ.get("DADOS_DIR") or PASTA_PADRAO)


def pasta_da_ia() -> Path:
    """Onde ficam os arquivos que a IA grava: INVESTIGACOES_DIR ou a pasta dos dados."""
    pasta = os.environ.get("INVESTIGACOES_DIR")
    return PASTA_BACKEND / pasta if pasta else pasta_dos_dados()


def usa_blob() -> bool:
    """O Vercel cria BLOB_STORE_ID ao conectar o Blob ao projeto."""
    return bool(os.environ.get("BLOB_STORE_ID") or os.environ.get("BLOB_READ_WRITE_TOKEN"))


def ler(nome: str, pasta: Path | None = None) -> bytes:
    if pasta is None and usa_blob():
        return _do_blob(nome)
    try:
        return ((pasta or pasta_dos_dados()) / nome).read_bytes()
    except OSError as erro:
        raise ArquivoIndisponivel(
            f"Não foi possível ler {nome}. Confira a pasta indicada em DADOS_DIR."
        ) from erro


def ler_csv(nome: str, pasta: Path | None = None) -> list[dict[str, str]]:
    texto = ler(nome, pasta).decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(texto, newline="")))


def gravar_no_blob(nome: str, conteudo: bytes) -> None:
    """Quem grava é a rodada da IA, com `--blob`. O site só marca as vagas da análise ao vivo.

    Uma falha passageira tenta de novo depois de cada espera de `ESPERAS_ENTRE_TENTATIVAS`.
    """
    esperas = iter(ESPERAS_ENTRE_TENTATIVAS)
    while True:
        try:
            blob.put_blob(
                nome, conteudo, access="private", content_type="application/json", allow_overwrite=True,
                cache_control_max_age=60,
            )
            return
        except (BlobError, httpx2.HTTPError) as erro:
            espera = next(esperas, None) if isinstance(erro, PASSAGEIRAS) else None
            if espera is None:
                registro.error("Falha ao gravar %s no Vercel Blob: %s", nome, type(erro).__name__)
                raise ArquivoIndisponivel(f"Não foi possível gravar {nome} no Vercel Blob.") from erro
            registro.warning("Falha ao gravar %s no Vercel Blob: %s. Tentando de novo.", nome, type(erro).__name__)
            esperar(espera)


def contar_no_blob(prefixo: str) -> int:
    """Quantos arquivos há com este começo de nome."""
    try:
        return sum(1 for _ in blob.query_blobs(prefix=prefixo))
    except (BlobError, httpx2.HTTPError) as erro:
        raise ArquivoIndisponivel(f"Não foi possível contar {prefixo} no Vercel Blob.") from erro


def _do_blob(nome: str) -> bytes:
    try:
        return blob.get_blob(nome, access="private").body
    except (BlobError, httpx2.HTTPError) as erro:
        registro.error("Falha ao ler %s no Vercel Blob: %s: %s", nome, type(erro).__name__, erro)
        raise ArquivoIndisponivel(
            f"Não foi possível ler {nome} no Vercel Blob. Confira se o arquivo está lá, com esse nome exato."
        ) from erro


def ler_do_blob(nome: str) -> bytes | None:
    """Arquivo que pode não existir ainda. None quando não existe."""
    try:
        return blob.get_blob(nome, access="private").body
    except BlobNotFoundError:
        return None
    except (BlobError, httpx2.HTTPError) as erro:
        raise ArquivoIndisponivel(f"Não foi possível ler {nome} no Vercel Blob.") from erro
