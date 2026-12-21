"""Quantas análises ao vivo ainda cabem hoje. O link é público, e cada uma gasta dinheiro.

Com o Blob configurado, cada reserva é um arquivo vazio no Vercel Blob: vários servidores ao mesmo tempo não perdem a
conta um do outro. O nome tem só o dia e um número sorteado, nunca quem pediu. Sem o Blob, conta na memória.
"""

import logging
import threading
import uuid
from collections import Counter
from datetime import UTC, datetime

from repositories import armazenamento
from repositories.armazenamento import ArquivoIndisponivel, usa_blob

PASTA = "ao_vivo"
DO_DIA = "As análises ao vivo de hoje acabaram. Amanhã tem mais: a análise já gravada deste caso continua na tela."
DO_VISITANTE = "Você já usou as suas análises ao vivo de hoje. A análise já gravada deste caso continua na tela."
SEM_CONTAGEM = "Não deu para começar a análise ao vivo agora. Tente de novo daqui a pouco."

registro = logging.getLogger(__name__)


class Vagas:
    def __init__(self, por_dia: int, por_visitante: int) -> None:
        self._por_dia = por_dia
        self._por_visitante = por_visitante
        self._trava = threading.Lock()
        self._dia = ""
        self._usadas = 0  # as deste servidor
        self._visitantes: Counter[str] = Counter()  # só na memória
        self._acabou = False

    def reservar(self, visitante: str) -> str | None:
        """None quando há vaga, já descontada. Senão, a frase que explica a recusa."""
        hoje = datetime.now(UTC).date().isoformat()
        with self._trava:
            if hoje != self._dia:
                self._dia, self._usadas, self._visitantes, self._acabou = hoje, 0, Counter(), False
            # Sem ir ao Blob: quem insiste depois do fim não gasta as operações do plano.
            if self._acabou or self._usadas >= self._por_dia:
                return DO_DIA
            if self._visitantes[visitante] >= self._por_visitante:
                return DO_VISITANTE
            self._usadas += 1
            self._visitantes[visitante] += 1
        if not usa_blob():
            return None
        try:
            # Primeiro marca, depois conta: dois pedidos juntos não passam os dois pela última vaga.
            armazenamento.gravar_no_blob(f"{PASTA}/{hoje}/{uuid.uuid4().hex}.json", b"{}")
            marcadas = armazenamento.contar_no_blob(f"{PASTA}/{hoje}/")
        except ArquivoIndisponivel as erro:  # sem saber quantas foram, não gasta
            registro.warning("%s", erro)
            return SEM_CONTAGEM
        if marcadas > self._por_dia:
            with self._trava:
                self._acabou = self._dia == hoje
            return DO_DIA
        return None
