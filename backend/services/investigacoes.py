"""As investigações do agente: quem as faz é o script em lote; o servidor só as lê.

Aqui ficam a validade de cada uma e a troca da decisão da regra pela da IA. O arquivo é
com `repositories.investigacoes_json`.
"""

import hashlib
import json
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime

from agente.instrucoes import VERSAO
from agente.laco import TEMPO_LIMITE, Conversar, Investigacao
from agente.roteador import Medidor, Roteador
from repositories.investigacoes_json import ArquivoDeInvestigacoes
from services.decisao import Decisao
from services.fila import Excecao
from services.operacao import Operacao


def _assinatura(excecao: Excecao) -> str:
    """Muda quando muda algo que a IA leu para decidir."""
    p = excecao.pedido
    base = [p.tipo, p.status, p.valor, p.dias_atraso, excecao.risco.total]
    base += [[o.acao, o.custo, o.valor_recuperavel] for o in excecao.opcoes]
    return hashlib.sha256(json.dumps(base).encode()).hexdigest()[:16]


def _vigente(guardadas: dict[str, dict], excecao: Excecao) -> dict | None:
    """Ignora o que foi decidido com uma conta antiga."""
    guardada = guardadas.get(excecao.pedido.order_id)
    return guardada if guardada and guardada.get("assinatura") == _assinatura(excecao) else None


def _com_ia(guardadas: dict[str, dict], excecao: Excecao) -> Excecao:
    guardada = _vigente(guardadas, excecao)
    if guardada is None or excecao.liberado:  # o modelo não desfaz o que a regra liberou
        return excecao
    return replace(excecao, decisao=Decisao(guardada["decisao"], "ia", guardada["justificativa"]))


class Investigacoes:
    def __init__(self) -> None:
        self._arquivo = ArquivoDeInvestigacoes(VERSAO)

    def obter(self, excecao: Excecao) -> dict | None:
        return _vigente(self._arquivo.ler(), excecao)

    def revisao(self, excecao: Excecao) -> dict | None:
        """Só se a IA concorda com a regra e quão segura está: o resto cita dados do pedido."""
        guardada = self.obter(excecao)
        if guardada is None:
            return None
        return {"concorda": guardada["decisao"] == excecao.decisao.acao, "confianca": guardada["confianca"]}

    def aplicar(self, excecoes: Sequence[Excecao]) -> tuple[Excecao, ...]:
        """Troca a decisão da regra pela da IA nos pedidos investigados. A posição não muda."""
        guardadas = self._arquivo.ler()
        return tuple(_com_ia(guardadas, e) for e in excecoes) if guardadas else tuple(excecoes)

    def investigar(
        self,
        excecao: Excecao,
        operacao: Operacao,
        conversar: Conversar | None = None,
        tempo_limite: float = TEMPO_LIMITE,
    ) -> dict:
        """Roda o agente num pedido e grava o resultado no arquivo local."""
        medidor = Medidor(conversar or Roteador())
        investigacao = Investigacao(excecao, operacao, medidor, tempo_limite)
        decisao = investigacao.executar()
        guardada = {
            "versao": VERSAO,
            "assinatura": _assinatura(excecao),
            **medidor.registro(),
            "gerado_em": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            **{c: decisao[c] for c in ("decisao", "confianca", "diagnostico", "evidencias", "justificativa")},
            "mensagem": {c: decisao["mensagem"][c] for c in ("destinatario", "assunto", "texto")},
            "passos": investigacao.passos,
        }
        self._arquivo.guardar(excecao.pedido.order_id, guardada)
        return guardada
