"""Onde ficam os arquivos: uma pasta na máquina local, o Vercel Blob no site publicado."""

import logging
import os
from pathlib import Path

import httpx2
from vercel.blob import BlobError, BlobNotFoundError
from vercel.blob import sync as blob

PASTA_BACKEND = Path(__file__).resolve().parent
PASTA_PADRAO = "../dados"

registro = logging.getLogger(__name__)


class ArquivoIndisponivel(Exception):
    """O arquivo não existe ou não pôde ser lido. O texto vai para a tela."""


def pasta_dos_dados() -> Path:
    """Caminho relativo conta a partir de backend/; absoluto vale como está."""
    return PASTA_BACKEND / (os.environ.get("DADOS_DIR") or PASTA_PADRAO)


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


def _do_blob(nome: str) -> bytes:
    try:
        return blob.get_blob(nome, access="private").body
    except (BlobError, httpx2.HTTPError) as erro:
        registro.error("Falha ao ler %s no Vercel Blob: %s: %s", nome, type(erro).__name__, erro)
        raise ArquivoIndisponivel(
            f"Não foi possível ler {nome} no Vercel Blob. Confira se o arquivo está lá, com esse nome exato."
        ) from erro


def ler_do_blob(nome: str, atual: bool = False) -> bytes | None:
    """Arquivo que o próprio site grava. None quando ele ainda não existe.

    Depois de uma gravação, o cache pode devolver a versão antiga por até 60 segundos.
    Com atual=True a leitura não passa por ele.
    """
    try:
        return blob.get_blob(_sem_cache(nome) if atual else nome, access="private").body
    except BlobNotFoundError:
        return None
    except (BlobError, httpx2.HTTPError) as erro:
        raise ArquivoIndisponivel(f"Não foi possível ler {nome} no Vercel Blob.") from erro


def gravar_no_blob(nome: str, conteudo: bytes) -> None:
    try:
        blob.put_blob(
            nome, conteudo, access="private", content_type="application/json", allow_overwrite=True
        )
    except (BlobError, httpx2.HTTPError) as erro:
        raise ArquivoIndisponivel(f"Não foi possível gravar {nome} no Vercel Blob.") from erro


def _sem_cache(nome: str) -> str:
    """O SDK de Python não tem essa opção. O de JavaScript (useCache: false) usa este parâmetro."""
    loja = os.environ.get("BLOB_STORE_ID", "").strip().removeprefix("store_")
    if not loja:  # vercel_blob_rw_<loja>_<segredo>
        loja = os.environ.get("BLOB_READ_WRITE_TOKEN", "").removeprefix("vercel_blob_rw_").partition("_")[0]
    return f"https://{loja.lower()}.private.blob.vercel-storage.com/{nome}?cache=0"
