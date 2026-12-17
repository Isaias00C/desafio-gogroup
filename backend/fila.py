"""Monta a fila (risco, decisão e posição) e a compara com a ordem de chegada."""

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

from dados import Pedido
from decisao import Decisao, Decisor, decidir_por_regra, reais
from premissas import CAPACIDADE_DIA, CENARIOS, PADRAO, Premissas
from risco import Opcao, Risco, avaliar_opcoes, calcular_risco, contar_excecoes_por_cliente


@dataclass(frozen=True)
class Excecao:
    pedido: Pedido
    risco: Risco
    opcoes: tuple[Opcao, ...]
    decisao: Decisao
    posicao: int | None = None  # alarme falso não ocupa lugar na fila

    @property
    def opcao(self) -> Opcao:
        """Os números da ação decidida. Saem do cálculo, nunca de quem decidiu."""
        return next(opcao for opcao in self.opcoes if opcao.acao == self.decisao.acao)

    @property
    def valor_recuperavel(self) -> float:
        return self.opcao.valor_recuperavel

    @property
    def custo_acao(self) -> float:
        return self.opcao.custo

    @property
    def tratar_hoje(self) -> bool:
        return self.posicao is not None and self.posicao <= CAPACIDADE_DIA


def montar_fila(
    pedidos: Sequence[Pedido],
    premissas: Premissas = PADRAO,
    decisor: Decisor = decidir_por_regra,
) -> list[Excecao]:
    """Pedidos do maior para o menor valor recuperável, com os alarmes falsos no fim, sem posição."""
    por_cliente = contar_excecoes_por_cliente(pedidos)
    avaliados = []
    for pedido in pedidos:
        risco = calcular_risco(pedido, por_cliente[pedido.customer_id], premissas)
        opcoes = avaliar_opcoes(pedido, risco, premissas)
        decisao = decisor(pedido, risco, opcoes)
        if decisao.acao not in [opcao.acao for opcao in opcoes]:
            raise ValueError(f"Ação {decisao.acao} não é possível para o pedido {pedido.order_id}.")
        avaliados.append(Excecao(pedido, risco, tuple(opcoes), decisao))

    avaliados.sort(
        key=lambda e: (
            e.pedido.alarme_falso,
            -e.valor_recuperavel,
            -e.risco.total,
            e.pedido.data_abertura,
            e.pedido.order_id,
        )
    )
    return [
        e if e.pedido.alarme_falso else replace(e, posicao=posicao)
        for posicao, e in enumerate(avaliados, start=1)
    ]


def na_fila(excecoes: Sequence[Excecao]) -> list[Excecao]:
    """Só o que ocupa o time: os alarmes falsos são encerrados em lote."""
    return [e for e in excecoes if not e.pedido.alarme_falso]


def por_ordem_de_chegada(excecoes: Sequence[Excecao]) -> list[Excecao]:
    return sorted(na_fila(excecoes), key=lambda e: (e.pedido.data_abertura, e.pedido.order_id))


def por_valor_pago(excecoes: Sequence[Excecao]) -> list[Excecao]:
    return sorted(na_fila(excecoes), key=lambda e: (-e.pedido.valor, e.pedido.order_id))


def motivo(excecao: Excecao) -> str:
    return f"{excecao.decisao.justificativa.rstrip('.')}. {_explicar_posicao(excecao)}."


def _explicar_posicao(excecao: Excecao) -> str:
    if excecao.posicao is None:
        return "Fora da fila: os alarmes falsos são encerrados em lote"
    lugar = f"{excecao.posicao:,}º da fila".replace(",", ".")
    if excecao.decisao.origem == "ia":
        return f"{lugar}, posição calculada pela regra"
    valor = excecao.valor_recuperavel
    if valor < 0:
        return f"{lugar}: tratar custa {reais(-valor)} a mais do que recupera, por isso fica no fim"
    if valor == 0:
        return f"{lugar}: ainda não há perda prevista para evitar"
    grupo = "um dos maiores valores, por isso entra hoje" if excecao.tratar_hoje else "menos que os tratados hoje"
    return f"{lugar}: recupera {reais(valor)}, {grupo}"


def somar_recuperavel(excecoes: Sequence[Excecao]) -> float:
    return round(sum(e.valor_recuperavel for e in excecoes), 2)


def comparar_hoje(excecoes: Sequence[Excecao]) -> dict[str, float]:
    nossa = somar_recuperavel(na_fila(excecoes)[:CAPACIDADE_DIA])
    chegada = somar_recuperavel(por_ordem_de_chegada(excecoes)[:CAPACIDADE_DIA])
    return {"nossa_fila": nossa, "ordem_chegada": chegada, "ganho": round(nossa - chegada, 2)}


def curva(excecoes: Sequence[Excecao]) -> list[dict[str, float]]:
    """Um ponto por dia de trabalho, com pedidos e valores acumulados."""
    nossa = na_fila(excecoes)
    chegada = por_ordem_de_chegada(excecoes)
    pontos = []
    for dia in range(1, math.ceil(len(nossa) / CAPACIDADE_DIA) + 1):
        tratados = min(dia * CAPACIDADE_DIA, len(nossa))
        pontos.append({
            "dia": dia,
            "pedidos": tratados,
            "nossa_fila": somar_recuperavel(nossa[:tratados]),
            "ordem_chegada": somar_recuperavel(chegada[:tratados]),
        })
    return pontos


def reavaliar(excecoes: Sequence[Excecao], premissas: Premissas) -> list[Excecao]:
    """Mesma ordem e mesmas decisões, com o valor medido por outras premissas.

    Reordenar daria vantagem à nossa fila. O teste é justamente ter montado a fila com
    uma estimativa e a realidade ser outra.
    """
    por_cliente = contar_excecoes_por_cliente(e.pedido for e in excecoes)
    reavaliadas = []
    for e in excecoes:
        risco = calcular_risco(e.pedido, por_cliente[e.pedido.customer_id], premissas)
        opcoes = tuple(avaliar_opcoes(e.pedido, risco, premissas))
        reavaliadas.append(replace(e, risco=risco, opcoes=opcoes))
    return reavaliadas


def testar_cenarios(excecoes: Sequence[Excecao]) -> list[dict[str, str | float]]:
    return [
        {"nome": c.nome, "descricao": c.descricao, **comparar_hoje(reavaliar(excecoes, c.premissas))}
        for c in CENARIOS
    ]
