"""Caminho antigo, desligado: quem executa é a análise da IA depois das travas (`services.analises`).

Nenhuma rota lê daqui. O que já foi mandado por ele ainda impede o envio repetido.

Quem chama o modelo é o script `scripts/executar_agente.py`; o servidor só lê o resultado.
Só entra o que a regra libera para hoje: as mensagens que saem sozinhas e os reenvios e
refações que cabem no teto de hoje.
"""

import hashlib
import json
from collections.abc import Sequence
from datetime import UTC, datetime

from agente import executor
from agente.laco import TEMPO_LIMITE, Conversar
from agente.roteador import Medidor
from repositories import correio
from repositories.execucoes_json import ArquivoDeExecucoes
from services.fila import Excecao

CAMPOS = ("resultado", "feito_em", "envio", "destinatario", "assunto", "texto", "motivo")


def candidatos(fila: Sequence[Excecao]) -> list[Excecao]:
    """Do maior valor recuperável para o menor."""
    liberados = (e for e in fila if e.envio_automatico or (e.liberado and e.dia_liberacao == 1))
    return sorted(liberados, key=lambda e: e.ordem_valor)


def tarefa_de(excecao: Excecao) -> executor.Tarefa:
    acao = excecao.acao_envio if excecao.envio_automatico else excecao.decisao.acao
    evitar = excecao.pedido.maquina if excecao.outra_impressora else None
    return executor.Tarefa(excecao.pedido, acao, evitar)


def _assinatura(tarefa: executor.Tarefa) -> str:
    """Muda quando muda a ação ou algo que a IA leu."""
    base = [tarefa.acao, executor.fatos(tarefa)]
    return hashlib.sha256(json.dumps(base, ensure_ascii=False).encode()).hexdigest()[:16]


def _vigente(guardadas: dict[str, dict], excecao: Excecao) -> dict | None:
    guardada = guardadas.get(excecao.pedido.order_id)
    return guardada if guardada and guardada.get("assinatura") == _assinatura(tarefa_de(excecao)) else None


class Execucoes:
    def __init__(self) -> None:
        self._arquivo = ArquivoDeExecucoes(executor.VERSAO)

    def vigentes(self, fila: Sequence[Excecao]) -> dict[str, dict]:
        """Por número do pedido, só o que vai para a tela e ainda vale para o que a regra libera."""
        guardadas = self._arquivo.ler()
        if not guardadas:
            return {}
        achadas = {e.pedido.order_id: _vigente(guardadas, e) for e in candidatos(fila)}
        return {o: {c: g.get(c) for c in CAMPOS} for o, g in achadas.items() if g}

    def pendentes(self, fila: Sequence[Excecao]) -> list[Excecao]:
        guardadas = self._arquivo.ler()
        return [e for e in candidatos(fila) if _vigente(guardadas, e) is None]

    def executar(self, excecao: Excecao, conversar: Conversar, tempo_limite: float = TEMPO_LIMITE) -> dict:
        """A IA decide, o e-mail sai (simulado ou de teste) e o resultado vai para a caixa de saída."""
        tarefa = tarefa_de(excecao)
        medidor = Medidor(conversar)
        feito = executor.decidir(tarefa, medidor, tempo_limite)
        envio = None
        if feito["resultado"] == "enviado":
            envio = correio.enviar(feito["destinatario"], feito["assunto"], feito["texto"])
        guardada = {
            "versao": executor.VERSAO,
            "assinatura": _assinatura(tarefa),
            **medidor.registro(),
            "feito_em": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "acao": tarefa.acao,
            "envio": envio,
            **feito,
        }
        self._arquivo.guardar(excecao.pedido.order_id, guardada)
        return guardada
