"""O arquivo `investigacoes.json`: na pasta dos dados ou, no site publicado, no Vercel Blob.

Aqui nada é gravado no Blob: o script escreve sempre o arquivo local. Quem decide se uma
investigação ainda vale é `services.investigacoes`.
"""

import json
import logging
import os
import threading
import time
from pathlib import Path

from repositories.armazenamento import PASTA_BACKEND, ArquivoIndisponivel, ler_do_blob, pasta_dos_dados, usa_blob

ARQUIVO = "investigacoes.json"
RELER_BLOB_SEGUNDOS = 60

registro = logging.getLogger(__name__)


class ArquivoDeInvestigacoes:
    """As investigações feitas pela versão dada do agente, relidas quando o arquivo muda."""

    def __init__(self, versao: int) -> None:
        self._versao = versao
        self._trava = threading.Lock()
        self._guardadas: dict[str, dict] = {}
        self._lido_em: tuple[str, int] | None = None
        self._reler_blob_em = 0.0

    def ler(self) -> dict[str, dict]:
        """Por número do pedido. O dicionário devolvido não muda depois."""
        with self._trava:
            self._ler_arquivo()
            return self._guardadas

    def guardar(self, order_id: str, guardada: dict) -> None:
        with self._trava:
            self._ler_arquivo()
            self._guardadas = {**self._guardadas, order_id: guardada}
            self._gravar()

    def _ler_arquivo(self) -> None:
        if usa_blob():
            self._ler_blob()
            return
        caminho = _caminho()
        try:
            versao = (str(caminho), caminho.stat().st_mtime_ns)
            if versao == self._lido_em:
                return
            conteudo = caminho.read_bytes()
        except OSError:
            return
        if self._juntar(conteudo):
            self._lido_em = versao

    def _ler_blob(self) -> None:
        agora = time.monotonic()
        if agora < self._reler_blob_em:
            return
        self._reler_blob_em = agora + RELER_BLOB_SEGUNDOS
        try:
            conteudo = ler_do_blob(ARQUIVO)
        except ArquivoIndisponivel as erro:
            registro.warning("%s Segue o que está em memória", erro)
            return
        if conteudo is not None:
            self._juntar(conteudo)

    def _juntar(self, arquivo: bytes) -> bool:
        try:
            todas = dict(json.loads(arquivo)["investigacoes"])
            self._guardadas = {o: g for o, g in todas.items() if g.get("versao") == self._versao}
        except (ValueError, KeyError, TypeError, AttributeError):
            registro.warning("O arquivo de investigações está ilegível e foi ignorado")
            return False
        return True

    def _gravar(self) -> None:
        conteudo = json.dumps({"investigacoes": self._guardadas}, ensure_ascii=False, indent=1)
        caminho = _caminho()
        temporario = caminho.with_suffix(f".{os.getpid()}.tmp")
        temporario.write_text(conteudo, encoding="utf-8")
        temporario.replace(caminho)
        self._lido_em = (str(caminho), caminho.stat().st_mtime_ns)


def _caminho() -> Path:
    pasta = os.environ.get("INVESTIGACOES_DIR")
    return (PASTA_BACKEND / pasta if pasta else pasta_dos_dados()) / ARQUIVO
