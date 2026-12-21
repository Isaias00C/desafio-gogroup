"""Um arquivo JSON com um registro por pedido: na pasta dos dados ou, no site publicado, no Vercel Blob.

Só grava no Blob quem pede (`gravar_no_blob`, a rodada com `--blob`); os demais escrevem sempre o
arquivo local. Quem decide se um registro ainda vale é o serviço que o usa.
"""

import json
import logging
import os
import threading
import time
from pathlib import Path

from repositories import armazenamento
from repositories.armazenamento import ArquivoIndisponivel, ler_do_blob, pasta_da_ia, usa_blob

RELER_BLOB_SEGUNDOS = 60
GRAVACOES_POR_ENVIO = 10  # o plano do Vercel limita as gravações no Blob por mês

registro = logging.getLogger(__name__)


class ArquivoPorPedido:
    """Os registros feitos pela versão dada do agente, relidos quando o arquivo muda."""

    def __init__(self, arquivo: str, chave: str, versao: int, gravar_no_blob: bool = False) -> None:
        self._arquivo = arquivo
        self._chave = chave  # a chave do JSON que guarda os registros
        self._versao = versao
        self._trava = threading.Lock()
        self._guardadas: dict[str, dict] = {}
        self._lido_em: tuple[str, int] | None = None
        self._reler_blob_em = 0.0
        self._conteudo: bytes | None = None  # igual ao anterior, os registros continuam os mesmos objetos
        self._no_blob = gravar_no_blob
        self._lido_do_blob = False
        self._por_enviar = 0

    def ler(self) -> dict[str, dict]:
        """Por número do pedido. O dicionário devolvido não muda depois."""
        with self._trava:
            self._ler_arquivo()
            return self._guardadas

    def guardar(self, order_id: str, guardada: dict) -> None:
        self.guardar_varios({order_id: guardada})

    def guardar_varios(self, registros: dict[str, dict]) -> None:
        """Uma gravação só, para quantos registros forem."""
        if not registros:
            return
        with self._trava:
            self._ler_arquivo()
            self._guardadas, self._conteudo = {**self._guardadas, **registros}, None
            self._gravar()

    def enviar(self) -> None:
        """Manda ao Blob o que ainda não foi. Sem `gravar_no_blob`, não faz nada."""
        with self._trava:
            self._enviar()

    def _enviar(self) -> None:
        if self._por_enviar:
            armazenamento.gravar_no_blob(self._arquivo, self._serializar().encode("utf-8"))
            self._por_enviar = 0

    def _serializar(self) -> str:
        return json.dumps({self._chave: self._guardadas}, ensure_ascii=False, indent=1)

    def _caminho(self) -> Path:
        return pasta_da_ia() / self._arquivo

    def _ler_arquivo(self) -> None:
        if self._no_blob:
            self._ler_para_gravar()
            return
        if usa_blob():
            self._ler_blob()
            return
        caminho = self._caminho()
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
            conteudo = ler_do_blob(self._arquivo)
        except ArquivoIndisponivel as erro:
            registro.warning("%s Segue o que está em memória", erro)
            return
        if conteudo is not None:
            self._juntar(conteudo)

    def _ler_para_gravar(self) -> None:
        """Uma vez só. Sem conseguir ler o que já existe, não se grava: apagaria o que está lá."""
        if self._lido_do_blob:
            return
        conteudo = ler_do_blob(self._arquivo)
        if conteudo is not None and not self._juntar(conteudo):
            raise ArquivoIndisponivel(f"O arquivo {self._arquivo} no Vercel Blob está ilegível.")
        self._lido_do_blob = True

    def _juntar(self, arquivo: bytes) -> bool:
        if arquivo == self._conteudo:
            return True
        try:
            todas = dict(json.loads(arquivo)[self._chave])
            self._guardadas = {o: g for o, g in todas.items() if g.get("versao") == self._versao}
        except (ValueError, KeyError, TypeError, AttributeError):
            registro.warning("O arquivo %s está ilegível e foi ignorado", self._arquivo)
            return False
        self._conteudo = arquivo
        return True

    def _gravar(self) -> None:
        if self._no_blob:
            self._por_enviar += 1
            if self._por_enviar >= GRAVACOES_POR_ENVIO:
                self._enviar()
            return
        conteudo = self._serializar()
        caminho = self._caminho()
        temporario = caminho.with_suffix(f".{os.getpid()}.tmp")
        temporario.write_text(conteudo, encoding="utf-8")
        temporario.replace(caminho)
        self._lido_em = (str(caminho), caminho.stat().st_mtime_ns)
