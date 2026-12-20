"""Os pedidos que o agente está analisando agora, em `andamento.json`: local ou, na rodada com `--blob`, no Blob.

A marca é só o número do pedido e a hora. Uma marca velha é de um processo que morreu e é ignorada.
Falhar ao marcar ou ler nunca interrompe a análise nem o site.
"""

import json
import logging
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from repositories import armazenamento
from repositories.armazenamento import ArquivoIndisponivel, pasta_da_ia, usa_blob

ARQUIVO = "andamento.json"
VALIDADE = timedelta(minutes=5)
RELER_BLOB_SEGUNDOS = 10

registro = logging.getLogger(__name__)


def _agora() -> datetime:
    return datetime.now(UTC)


class Andamento:
    def __init__(self, gravar_no_blob: bool = False) -> None:
        self._no_blob = gravar_no_blob
        self._marcas: dict[str, str] = {}  # pedido -> desde quando (só de quem grava no Blob)
        self._lidas: dict[str, str] = {}
        self._reler_em = 0.0

    @contextmanager
    def marcado(self, order_id: str) -> Iterator[None]:
        self._mudar(order_id, _agora().isoformat())
        try:
            yield
        finally:
            self._mudar(order_id, None)

    def encerrar(self) -> None:
        """No Blob, a retirada da última marca do lote. As anteriores saem junto com a marca seguinte."""
        if self._no_blob:
            self._gravar_no_blob()

    def pedidos(self) -> list[str]:
        limite = _agora() - VALIDADE
        validos = []
        for order_id, desde in self._ler().items():
            try:
                if datetime.fromisoformat(desde) > limite:
                    validos.append(order_id)
            except (TypeError, ValueError):
                continue
        return sorted(validos)

    def _mudar(self, order_id: str, desde: str | None) -> None:
        marcas = self._marcas if self._no_blob else self._ler_local()
        if desde is None:
            marcas.pop(order_id, None)
        else:
            marcas[order_id] = desde
        if not self._no_blob:
            self._gravar_local(marcas)
        elif desde is not None:  # retirar não grava: o plano do Vercel limita as gravações
            self._gravar_no_blob()

    def _serializar(self, marcas: dict[str, str]) -> str:
        return json.dumps({"andamento": marcas})

    def _gravar_no_blob(self) -> None:
        try:
            armazenamento.gravar_no_blob(ARQUIVO, self._serializar(self._marcas).encode("utf-8"))
        except ArquivoIndisponivel as erro:
            registro.warning("%s", erro)

    def _gravar_local(self, marcas: dict[str, str]) -> None:
        caminho = pasta_da_ia() / ARQUIVO
        temporario = caminho.with_suffix(f".{os.getpid()}.tmp")
        try:
            temporario.write_text(self._serializar(marcas), encoding="utf-8")
            temporario.replace(caminho)
        except OSError as erro:
            registro.warning("Não foi possível gravar %s: %s", ARQUIVO, type(erro).__name__)

    def _ler(self) -> dict[str, str]:
        if not usa_blob():
            return self._ler_local()
        if time.monotonic() >= self._reler_em:
            self._reler_em = time.monotonic() + RELER_BLOB_SEGUNDOS
            try:
                self._lidas = _marcas_de(armazenamento.ler_do_blob(ARQUIVO))
            except ArquivoIndisponivel as erro:
                registro.warning("%s", erro)
        return self._lidas

    def _ler_local(self) -> dict[str, str]:
        try:
            return _marcas_de((pasta_da_ia() / ARQUIVO).read_bytes())
        except OSError:
            return {}


def _marcas_de(conteudo: bytes | None) -> dict[str, str]:
    try:
        return dict(json.loads(conteudo)["andamento"]) if conteudo else {}
    except (ValueError, KeyError, TypeError):
        return {}
