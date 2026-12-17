"""Guarda as investigações do agente e protege a cota, que é de todos os visitantes."""

import hashlib
import json
import logging
import os
import threading
import time
from collections.abc import Sequence
from concurrent.futures import Future
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import cliente_groq
from agente import VERSAO, Investigacao, RespostaInvalida
from ambiente import inteiro
from armazenamento import (
    PASTA_BACKEND,
    ArquivoIndisponivel,
    gravar_no_blob,
    ler_do_blob,
    pasta_dos_dados,
    usa_blob,
)
from cliente_groq import FalhaDoGroq, LimiteAtingido, SemChave
from consultas import Operacao
from decisao import REQUER_APROVACAO, ROTULOS, Decisao
from fila import Excecao

ARQUIVO = "investigacoes.json"
LIMITE_DIARIO = 25
INTERVALO_SEGUNDOS = 20
RELER_BLOB_SEGUNDOS = 60

registro = logging.getLogger(__name__)


class Recusada(Exception):
    """A investigação não aconteceu. Traz o status HTTP e o texto para a tela."""

    def __init__(self, status: int, detalhe: str, esperar_segundos: int | None = None):
        super().__init__(detalhe)
        self.status = status
        self.detalhe = detalhe
        self.esperar_segundos = esperar_segundos


def _assinatura(excecao: Excecao) -> str:
    """Muda quando muda algo que a IA leu para decidir."""
    p = excecao.pedido
    base = [p.tipo, p.status, p.valor, p.dias_atraso, excecao.risco.total]
    base += [[o.acao, o.custo, o.valor_recuperavel] for o in excecao.opcoes]
    return hashlib.sha256(json.dumps(base).encode()).hexdigest()[:16]


class Investigacoes:
    def __init__(self) -> None:
        self._trava = threading.Lock()
        self._guardadas: dict[str, dict] = {}
        self._uso = {"dia": "", "quantidade": 0}
        self._em_andamento: dict[str, Future] = {}
        self._ultima_por_ip: dict[str, float] = {}
        self._groq_livre_em = 0.0
        self._lido_em: tuple[str, int] | None = None
        self._reler_blob_em = 0.0
        self._blob_lido = False

    # Leitura

    def obter(self, excecao: Excecao) -> dict | None:
        with self._trava:
            self._ler_arquivo()
            return self._vigente(excecao)

    def aplicar(self, excecoes: Sequence[Excecao]) -> tuple[Excecao, ...]:
        """Troca a decisão da regra pela da IA nos pedidos investigados. A posição não muda."""
        with self._trava:
            self._ler_arquivo()
            return tuple(self._com_ia(e) for e in excecoes) if self._guardadas else tuple(excecoes)

    def _com_ia(self, excecao: Excecao) -> Excecao:
        guardada = self._vigente(excecao)
        if guardada is None:
            return excecao
        return replace(excecao, decisao=Decisao(guardada["decisao"], "ia", guardada["justificativa"]))

    def _vigente(self, excecao: Excecao) -> dict | None:
        """Ignora o que foi decidido com uma conta antiga: o texto citaria valores velhos."""
        guardada = self._guardadas.get(excecao.pedido.order_id)
        return guardada if guardada and guardada.get("assinatura") == _assinatura(excecao) else None

    # Investigação

    def investigar(self, excecao: Excecao, operacao: Operacao, ip: str) -> dict:
        """Uma chamada por pedido: quem chega durante a investigação espera o mesmo resultado."""
        order_id = excecao.pedido.order_id
        with self._trava:
            self._ler_arquivo()
            guardada = self._vigente(excecao)
            if guardada:
                return responder(guardada, excecao, do_cache=True)
            andamento = self._em_andamento.get(order_id)
            if andamento is None:
                self._verificar_limites(ip)
                futuro = self._em_andamento[order_id] = Future()
        if andamento is not None:
            return responder(andamento.result(), excecao, do_cache=True)

        try:
            guardada = self._executar(excecao, operacao)
        except BaseException as erro:
            futuro.set_exception(erro)
            raise
        else:
            futuro.set_result(guardada)
        finally:
            with self._trava:
                del self._em_andamento[order_id]
        return responder(guardada, excecao, do_cache=False)

    def _executar(self, excecao: Excecao, operacao: Operacao) -> dict:
        investigacao = Investigacao(excecao, operacao)
        try:
            decisao = investigacao.executar()
        except SemChave:
            raise _sem_chave() from None
        except LimiteAtingido as limite:
            espera = limite.esperar_segundos or 60
            with self._trava:
                self._groq_livre_em = time.monotonic() + espera
            raise _groq_ocupado(espera) from None
        except RespostaInvalida:
            raise Recusada(502, "A IA não chegou a uma decisão válida para este pedido. Tente de novo.") from None
        except FalhaDoGroq:
            raise Recusada(502, "A IA não respondeu. Tente de novo em alguns instantes.") from None
        finally:
            registro.info("Investigação: %s chamadas, %s tokens", investigacao.chamadas, investigacao.tokens)

        guardada = {
            "versao": VERSAO,
            "assinatura": _assinatura(excecao),
            "modelo": cliente_groq.modelo_atual(),
            "gerado_em": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            **{c: decisao[c] for c in ("decisao", "confianca", "diagnostico", "evidencias", "justificativa")},
            "mensagem": {c: decisao["mensagem"][c] for c in ("destinatario", "assunto", "texto")},
            "passos": investigacao.passos,
        }
        with self._trava:
            self._ler_arquivo(atual=True)
            self._guardadas[excecao.pedido.order_id] = guardada
            self._gravar()
        return guardada

    def _verificar_limites(self, ip: str) -> None:
        if not cliente_groq.tem_chave():
            raise _sem_chave()
        agora = time.monotonic()
        if agora < self._groq_livre_em:
            raise _groq_ocupado(int(self._groq_livre_em - agora) + 1)

        intervalo = inteiro("IA_INTERVALO_SEGUNDOS", INTERVALO_SEGUNDOS)
        self._ultima_por_ip = {i: quando for i, quando in self._ultima_por_ip.items() if agora - quando < intervalo}
        if ip in self._ultima_por_ip:
            falta = int(self._ultima_por_ip[ip] + intervalo - agora) + 1
            raise Recusada(429, f"Aguarde {falta} segundos para investigar outro pedido.", falta)

        self._verificar_limite_diario()
        # Só aqui, depois das recusas, para cliques repetidos não gastarem a cota do Blob.
        self._ler_arquivo(atual=True)
        self._verificar_limite_diario()
        self._uso["quantidade"] += 1
        self._ultima_por_ip[ip] = agora
        self._gravar()

    def _verificar_limite_diario(self) -> None:
        momento = datetime.now(UTC)
        hoje = momento.date().isoformat()
        if self._uso["dia"] != hoje:
            self._uso = {"dia": hoje, "quantidade": 0}
        if self._uso["quantidade"] >= inteiro("IA_LIMITE_DIARIO", LIMITE_DIARIO):
            segundos = 86400 - (momento.hour * 3600 + momento.minute * 60 + momento.second)
            raise Recusada(
                429,
                "O limite de investigações de hoje acabou. Os pedidos já investigados continuam disponíveis.",
                segundos,
            )

    # Arquivo

    def _ler_arquivo(self, atual: bool = False) -> None:
        """Relê se outro processo gravou. O que está em memória não se perde."""
        if usa_blob():
            self._ler_blob(atual)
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

    def _ler_blob(self, atual: bool) -> None:
        """Cada servidor do Vercel tem a sua memória. O Blob é o que eles têm em comum."""
        agora = time.monotonic()
        if not atual and agora < self._reler_blob_em:
            return
        self._reler_blob_em = agora + RELER_BLOB_SEGUNDOS
        try:
            conteudo = ler_do_blob(ARQUIVO, atual)
        except ArquivoIndisponivel as erro:
            registro.warning("%s Segue o que está em memória", erro)
            self._blob_lido = False
            return
        self._blob_lido = True
        if conteudo is not None:
            self._juntar(conteudo)

    def _juntar(self, arquivo: bytes) -> bool:
        try:
            conteudo = json.loads(arquivo)
            todas, uso = dict(conteudo["investigacoes"]), dict(conteudo["uso"])
            guardadas = {o: g for o, g in todas.items() if g.get("versao") == VERSAO}
            uso = {"dia": str(uso["dia"]), "quantidade": int(uso["quantidade"])}
        except (ValueError, KeyError, TypeError, AttributeError):
            registro.warning("O arquivo de investigações está ilegível e foi ignorado")
            return False
        self._guardadas = {**guardadas, **self._mais_novas(guardadas)}
        self._uso = max(uso, self._uso, key=lambda u: (u["dia"], u["quantidade"]))
        return True

    def _mais_novas(self, do_arquivo: dict[str, dict]) -> dict[str, dict]:
        return {
            order_id: guardada
            for order_id, guardada in self._guardadas.items()
            if guardada["gerado_em"] >= do_arquivo.get(order_id, guardada)["gerado_em"]
        }

    def _gravar(self) -> None:
        """Sem permissão de escrita, ou com o Blob fora do ar, segue só em memória."""
        conteudo = json.dumps({"uso": self._uso, "investigacoes": self._guardadas}, ensure_ascii=False, indent=1)
        if usa_blob():
            self._gravar_blob(conteudo)
            return
        caminho = _caminho()
        temporario = caminho.with_suffix(f".{os.getpid()}.tmp")
        try:
            temporario.write_text(conteudo, encoding="utf-8")
            temporario.replace(caminho)
            self._lido_em = (str(caminho), caminho.stat().st_mtime_ns)
        except OSError:
            registro.info("Sem permissão para gravar as investigações; seguem só em memória")

    def _gravar_blob(self, conteudo: str) -> None:
        if not self._blob_lido:  # gravar sem ter lido apagaria o que os outros servidores guardaram
            return
        try:
            gravar_no_blob(ARQUIVO, conteudo.encode())
        except ArquivoIndisponivel as erro:
            registro.warning("%s Segue só em memória", erro, exc_info=erro)


def responder(guardada: dict, excecao: Excecao, do_cache: bool) -> dict:
    """Custo e valor saem sempre do cálculo atual, nunca do que foi guardado."""
    acao = guardada["decisao"]
    opcao = next(o for o in excecao.opcoes if o.acao == acao)
    return {
        "order_id": excecao.pedido.order_id,
        "modelo": guardada["modelo"],
        "gerado_em": guardada["gerado_em"],
        "do_cache": do_cache,
        "origem": "ia",
        "decisao": acao,
        "rotulo": ROTULOS[acao],
        "requer_aprovacao": acao in REQUER_APROVACAO,
        "custo": opcao.custo,
        "valor_recuperavel": opcao.valor_recuperavel,
        "decisao_regra": excecao.decisao.acao,
        "concorda_com_regra": acao == excecao.decisao.acao,
        "confianca": guardada["confianca"],
        "diagnostico": guardada["diagnostico"],
        "evidencias": guardada["evidencias"],
        "justificativa": guardada["justificativa"],
        "mensagem": guardada["mensagem"],
        "passos": guardada["passos"],
    }


def _caminho() -> Path:
    pasta = os.environ.get("INVESTIGACOES_DIR")
    return (PASTA_BACKEND / pasta if pasta else pasta_dos_dados()) / ARQUIVO


def _sem_chave() -> Recusada:
    return Recusada(503, "O agente de IA não está configurado: falta a variável GROQ_API_KEY no servidor.")


def _groq_ocupado(segundos: int) -> Recusada:
    minutos = round(segundos / 60)
    espera = f"{segundos} segundos" if segundos < 90 else f"cerca de {minutos} minutos"
    return Recusada(429, f"O serviço de IA atingiu o limite de uso. Tente de novo em {espera}.", segundos)
