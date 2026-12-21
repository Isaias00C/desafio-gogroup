"""As investigações do agente: quem as faz é o script em lote; o servidor só as lê.

Aqui fica a validade de cada uma. Ela não muda a decisão do caso: isso é da análise. O arquivo é
com `repositories.investigacoes_json`.
"""

import hashlib
import json
from datetime import UTC, datetime

from agente.instrucoes import VERSAO
from agente.laco import TEMPO_LIMITE, Conversar, Investigacao
from agente.roteador import Medidor, Roteador
from repositories.investigacoes_json import ArquivoDeInvestigacoes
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
