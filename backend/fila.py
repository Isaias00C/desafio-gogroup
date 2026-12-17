"""Monta a fila (risco, decisão e posição) e a compara com a ordem de chegada."""

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

import envio_automatico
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
    envio_automatico: bool = False  # a mensagem sai sozinha (simulada) e não ocupa o time
    para_pessoa_motivo: str | None = None  # candidato ao envio que ficou para uma pessoa
    acao_envio: str | None = None  # ação da regra nos candidatos; a IA não muda o que saiu
    tratar_hoje: bool = False  # está na lista do dia do time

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
    return _numerar(avaliados)


def _numerar(ordenadas: Sequence[Excecao]) -> list[Excecao]:
    """Dá a posição, separa o que sai sozinho e marca a lista do dia do time."""
    fila, do_time_ate_aqui = [], 0
    for posicao, e in enumerate(ordenadas, start=1):
        if e.pedido.alarme_falso:
            fila.append(e)
            continue
        enviar, para_pessoa = envio_automatico.classificar(e.pedido, e.decisao.acao, e.valor_recuperavel)
        do_time_ate_aqui += not enviar
        fila.append(replace(
            e,
            posicao=posicao,
            envio_automatico=enviar,
            para_pessoa_motivo=para_pessoa,
            acao_envio=e.decisao.acao if enviar or para_pessoa else None,
            tratar_hoje=not enviar and do_time_ate_aqui <= CAPACIDADE_DIA,
        ))
    return fila


def na_fila(excecoes: Sequence[Excecao]) -> list[Excecao]:
    """Só o que ocupa o time: os alarmes falsos são encerrados em lote."""
    return [e for e in excecoes if not e.pedido.alarme_falso]


def por_ordem_de_chegada(excecoes: Sequence[Excecao]) -> list[Excecao]:
    return sorted(na_fila(excecoes), key=lambda e: (e.pedido.data_abertura, e.pedido.order_id))


def por_valor_pago(excecoes: Sequence[Excecao]) -> list[Excecao]:
    return sorted(na_fila(excecoes), key=lambda e: (-e.pedido.valor, e.pedido.order_id))


def enviados(excecoes: Sequence[Excecao]) -> list[Excecao]:
    return [e for e in excecoes if e.envio_automatico]


def para_pessoa(excecoes: Sequence[Excecao]) -> list[Excecao]:
    return [e for e in excecoes if e.para_pessoa_motivo]


def do_time(ordenadas: Sequence[Excecao]) -> list[Excecao]:
    """O que o time trata num dia, na ordem recebida, sem o que já saiu sozinho."""
    return [e for e in ordenadas if not e.envio_automatico][:CAPACIDADE_DIA]


def motivo(excecao: Excecao) -> str:
    return f"{excecao.decisao.justificativa.rstrip('.')}. {_explicar_posicao(excecao)}."


def _explicar_posicao(excecao: Excecao) -> str:
    if excecao.posicao is None:
        return "Fora da fila: os alarmes falsos são encerrados em lote"
    lugar = f"{excecao.posicao:,}º da fila".replace(",", ".")
    if excecao.decisao.origem == "ia":
        saiu = f"; o envio automático ({_nome_do_envio(excecao)}) já saiu" if excecao.envio_automatico else ""
        return f"{lugar}, posição calculada pela regra{saiu}"
    valor = excecao.valor_recuperavel
    if excecao.envio_automatico:
        envio = f"com envio automático ({_nome_do_envio(excecao)})"
        return f"{lugar}: recupera {reais(valor)} {envio}, sem ocupar o time"
    if valor < 0:
        return f"{lugar}: tratar custa {reais(-valor)} a mais do que recupera, por isso fica no fim"
    if valor == 0:
        return f"{lugar}: ainda não há perda prevista para evitar"
    grupo = "um dos maiores valores, por isso entra hoje" if excecao.tratar_hoje else "menos que os tratados hoje"
    return f"{lugar}: recupera {reais(valor)}, {grupo}"


def _nome_do_envio(excecao: Excecao) -> str:
    return envio_automatico.NOMES[excecao.acao_envio]


def somar_recuperavel(excecoes: Sequence[Excecao]) -> float:
    return round(sum(e.valor_recuperavel for e in excecoes), 2)


def comparar_hoje(excecoes: Sequence[Excecao]) -> dict[str, float]:
    nossa = somar_recuperavel(na_fila(excecoes)[:CAPACIDADE_DIA])
    chegada = somar_recuperavel(por_ordem_de_chegada(excecoes)[:CAPACIDADE_DIA])
    return {"nossa_fila": nossa, "ordem_chegada": chegada, "ganho": round(nossa - chegada, 2)}


def comparar_com_envio(excecoes: Sequence[Excecao]) -> dict[str, float]:
    """Os mesmos envios automáticos nas duas ordens, mais um dia do time em cada uma."""
    automaticos = enviados(na_fila(excecoes))
    return {
        "nossa_fila_com_envio": somar_recuperavel(automaticos + do_time(na_fila(excecoes))),
        "ordem_chegada_com_envio": somar_recuperavel(automaticos + do_time(por_ordem_de_chegada(excecoes))),
    }


def curva(excecoes: Sequence[Excecao]) -> list[dict[str, float]]:
    """Um ponto por dia de trabalho, com pedidos e valores acumulados."""
    nossa = na_fila(excecoes)
    chegada = por_ordem_de_chegada(excecoes)
    automaticos = enviados(nossa)
    restante = [e for e in nossa if not e.envio_automatico]
    pontos = []
    for dia in range(1, math.ceil(len(nossa) / CAPACIDADE_DIA) + 1):
        tratados = min(dia * CAPACIDADE_DIA, len(nossa))
        pontos.append({
            "dia": dia,
            "pedidos": tratados,
            "nossa_fila": somar_recuperavel(nossa[:tratados]),
            "ordem_chegada": somar_recuperavel(chegada[:tratados]),
            "nossa_fila_com_envio": somar_recuperavel(automaticos + restante[: dia * CAPACIDADE_DIA]),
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
    cenarios = []
    for c in CENARIOS:
        medidas = reavaliar(excecoes, c.premissas)  # quem é enviado não muda com o cenário
        cenarios.append({
            "nome": c.nome,
            "descricao": c.descricao,
            **comparar_hoje(medidas),
            **comparar_com_envio(medidas),
        })
    return cenarios
