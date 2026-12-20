"""O laço do agente: investiga um pedido e registra a tratativa.

O modelo decide o que consultar, lê os resultados e pode consultar de novo. Só termina
quando registra uma decisão que passa na validação. O código conduz o laço, limita passos
e tempo, e anota o que foi realmente consultado.
"""

import json
import time
from collections.abc import Callable

from agente.provedores import ChamadaInvalida, FalhaDoModelo, LimiteAtingido
from agente.roteador import Roteador
from agente.consultas import CONSULTAS
from agente.fatos import descrever
from agente.ferramentas import SO_REGISTRAR, montar_ferramentas
from agente.instrucoes import INSTRUCOES
from agente.validacao import ler_argumentos, validar
from services.decisao import ROTULOS
from services.fila import Excecao
from services.operacao import Operacao

MAXIMO_DE_CHAMADAS = 6
TEMPO_LIMITE = 55.0  # segundos, somando as esperas
CONSULTAS_OBRIGATORIAS = ("consultar_pedido", "avaliar_opcoes")
PODEM_REPETIR_O_ERRO = ("reenviar", "refazer_personalizacao")  # exigem investigar a causa

Conversar = Callable[[list[dict], list[dict], str | dict, float], dict]


class RespostaInvalida(Exception):
    """O modelo não chegou a uma decisão válida, mesmo com uma segunda chance."""


class Investigacao:
    """Uma conversa com o modelo sobre um pedido, do início ao registro da decisão."""

    def __init__(
        self,
        excecao: Excecao,
        operacao: Operacao,
        conversar: Conversar | None = None,
        tempo_limite: float = TEMPO_LIMITE,
    ):
        self.excecao = excecao
        self.operacao = operacao
        self.conversar = conversar or Roteador()
        self.ferramentas = montar_ferramentas([opcao.acao for opcao in excecao.opcoes])
        self.limite = time.monotonic() + tempo_limite
        self.passos: list[dict[str, str]] = []
        self.consultado: dict[str, str] = {}
        self.falhas = 0
        self.tokens = 0
        self.chamadas = 0
        self.mensagens: list[dict] = [
            {"role": "system", "content": INSTRUCOES},
            {"role": "user", "content": self._apresentar()},
        ]

    def _apresentar(self) -> str:
        fatos = " ".join(descrever(self.excecao.pedido))
        return f"Investigue o pedido {self.excecao.pedido.order_id}. Fatos conferidos: {fatos}"

    def executar(self) -> dict:
        """Devolve a decisão validada, com os campos de `registrar_decisao`."""
        while self.chamadas < MAXIMO_DE_CHAMADAS:
            decisao = self._avancar()
            if decisao is not None:
                return decisao
        raise RespostaInvalida

    def _avancar(self) -> dict | None:
        # Nas duas últimas chamadas só resta decidir, com folga para uma correção.
        pode_decidir = all(nome in self.consultado for nome in CONSULTAS_OBRIGATORIAS)
        no_fim = self.chamadas >= MAXIMO_DE_CHAMADAS - 2
        try:
            resposta = self._chamar(SO_REGISTRAR if pode_decidir and no_fim else "required")
            mensagem = resposta["choices"][0]["message"]
            chamadas = mensagem.get("tool_calls") or []
        except ChamadaInvalida:
            chamadas = []
        except (KeyError, IndexError, TypeError, AttributeError):
            raise FalhaDoModelo from None
        if not chamadas:
            self._contar_falha()
            self.mensagens.append({"role": "user", "content": "Responda chamando uma das ferramentas, com JSON válido."})
            return None

        self.mensagens.append({"role": "assistant", "content": mensagem.get("content") or "", "tool_calls": chamadas})
        for chamada in chamadas:
            funcao = chamada["function"]
            argumentos = ler_argumentos(funcao.get("arguments"))
            if funcao["name"] == "registrar_decisao":
                erros = self._conferir(argumentos)
                if not erros:
                    self.passos.append({
                        "ferramenta": "registrar_decisao",
                        "resumo": f"Decisão registrada: {ROTULOS[argumentos['decisao']].lower()}",
                    })
                    return argumentos
                self._contar_falha()
                resultado = {"erro": "Decisão recusada. Corrija e registre de novo.", "problemas": erros}
            else:
                resultado = self._consultar(argumentos)
            self.mensagens.append({
                "role": "tool",
                "tool_call_id": chamada["id"],
                "name": funcao["name"],
                "content": json.dumps(resultado, ensure_ascii=False, separators=(",", ":")),
            })
        return None

    def _chamar(self, escolha: str | dict) -> dict:
        """Uma chamada ao modelo. Se o provedor pedir uma espera que cabe no tempo, espera."""
        while True:
            restante = self.limite - time.monotonic()
            if restante <= 1:
                raise FalhaDoModelo
            self.chamadas += 1
            try:
                resposta = self.conversar(self.mensagens, self.ferramentas, escolha, restante)
            except LimiteAtingido as limite:
                espera = limite.esperar_segundos
                restante = self.limite - time.monotonic()
                if limite.diario or espera is None or espera > restante - 10 or self.chamadas >= MAXIMO_DE_CHAMADAS:
                    raise
                time.sleep(espera)
                continue
            self.tokens += (resposta.get("usage") or {}).get("total_tokens", 0)
            return resposta

    def _contar_falha(self) -> None:
        self.falhas += 1
        if self.falhas > 1:
            raise RespostaInvalida

    def _consultar(self, argumentos: dict | None) -> dict:
        pedidas = (argumentos or {}).get("consultas")
        if not isinstance(pedidas, list) or not pedidas:
            return {"erro": "Informe ao menos uma consulta."}
        resultados = {}
        for nome in dict.fromkeys(str(p) for p in pedidas):
            if nome not in CONSULTAS:
                resultados[nome] = "Consulta inexistente."
            elif nome in self.consultado:
                resultados[nome] = "Já consultado; veja o resultado acima."
            else:
                resultado = CONSULTAS[nome][1](self.excecao, self.operacao)
                resultados[nome] = resultado.dados
                self.consultado[nome] = json.dumps(resultado.dados, ensure_ascii=False)
                self.passos.append({"ferramenta": nome, "resumo": resultado.resumo})
        return resultados

    def _conferir(self, argumentos: dict | None) -> list[str]:
        if argumentos is None:
            return ["os argumentos não são um JSON válido"]
        obrigatorias = list(CONSULTAS_OBRIGATORIAS)
        if argumentos.get("decisao") in PODEM_REPETIR_O_ERRO:
            obrigatorias.append("investigar_causa")
        faltam = [nome for nome in obrigatorias if nome not in self.consultado]
        if faltam:
            return [f"consulte antes: {', '.join(faltam)}"]
        consultado = "\n".join(self.consultado.values())
        return validar(argumentos, self.excecao.pedido, self.excecao.opcoes, consultado)
