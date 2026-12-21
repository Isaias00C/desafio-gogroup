"""Monta a fila (risco, decisão e posição) e a compara com a ordem de chegada."""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from itertools import islice

from services import envio_automatico, esforco, liberacao
from services.decisao import REQUER_APROVACAO, Decisao, Decisor, decidir_por_regra
from services.pedidos import Pedido
from services.premissas import (
    CAPACIDADE_DIA,
    CENARIOS,
    PADRAO,
    RESERVA_ATRASO_VAGAS,
    STATUS_DE_ESPERA,
    Premissas,
)
from services.regras import Regras, carregar_regras
from services.risco import Opcao, Risco, avaliar_opcoes, calcular_risco, contar_excecoes_por_cliente, trocar_custo


@dataclass(frozen=True)
class Excecao:
    pedido: Pedido
    risco: Risco
    opcoes: tuple[Opcao, ...]
    decisao: Decisao
    posicao: int | None = None  # alarme falso não ocupa lugar na fila
    envio_automatico: bool = False  # a mensagem sai sozinha (simulada) e não ocupa o time
    vai_para_pessoa: bool = False  # já esperava resposta: o agente acompanha e ela só volta se precisar
    acao_envio: str | None = None  # ação da regra nos candidatos; a IA não muda o que saiu
    tratar_hoje: bool = False  # está na lista do dia do time
    ordem_valor: int = 0  # lugar só pelo valor, como seria a fila sem a reserva
    reserva_atraso: bool = False  # entrou numa vaga reservada aos atrasos mais longos
    nao_enviado: bool = False  # mensagem que não compensa: fica registrada e não vai para o time
    liberado: bool = False  # reenvio ou refação que sai sem aprovação
    dia_liberacao: int | None = None  # pelo teto diário; 1 é hoje
    regra_pessoa: str | None = None  # por que depende de uma pessoa (ver liberacao.MOTIVOS)
    outra_impressora: bool = False
    reenvio: Opcao | None = None  # nos casos acompanhados: o reenvio se o extravio for confirmado
    impedimento_reenvio: str | None = "regras_indisponiveis"  # None: esse reenvio sai sozinho
    lugar_sem_envio: int = 0  # lugar na nossa fila quando o time trata tudo
    reserva_sem_envio: bool = False
    travas_ia: tuple[str, ...] = ()  # por que a decisão da IA não saiu sozinha
    complexidade: int = esforco.SEM_ANALISE  # índice em `esforco.NIVEIS`; igual em todos sem a IA
    complexidade_origem: str | None = None  # `ia` ou `estimativa`
    ordem_plano: int | None = None  # lugar no plano do dia que a IA montou; None: fora dele

    @property
    def ocupa_vaga(self) -> bool:
        """O que o agente faz ou acompanha, ou não vale fazer, não gasta tempo do time."""
        return not (self.acao_envio or self.liberado or self.nao_enviado)

    @property
    def opcao(self) -> Opcao:
        """Os números da ação decidida. Saem do cálculo, nunca de quem decidiu."""
        return next(opcao for opcao in self.opcoes if opcao.acao == self.decisao.acao)

    @property
    def requer_aprovacao(self) -> bool:
        return self.decisao.acao in REQUER_APROVACAO

    @property
    def pede_aprovacao(self) -> bool:
        """A ação gasta dinheiro: se não saiu sozinha, alguém precisa aprovar."""
        return self.requer_aprovacao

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
    regras: Regras | None = None,
) -> list[Excecao]:
    """A fila do time, dia a dia: a reserva dos maiores atrasos e depois o maior valor recuperável.

    Com a IA (`fila_da_ia`), os casos mais simples vêm antes, e o valor desempata dentro de cada nível.

    Os alarmes falsos ficam no fim, sem posição. `regras` diz o que sai sem aprovação.
    """
    regras = regras or carregar_regras()
    por_cliente = contar_excecoes_por_cliente(pedidos)
    avaliados = []
    for pedido in pedidos:
        risco = calcular_risco(pedido, por_cliente[pedido.customer_id], premissas)
        opcoes = avaliar_opcoes(pedido, risco, premissas)
        decisao = decisor(pedido, risco, opcoes)
        if decisao.acao not in [opcao.acao for opcao in opcoes]:
            raise ValueError(f"Ação {decisao.acao} não é possível para o pedido {pedido.order_id}.")
        avaliados.append(Excecao(pedido, risco, tuple(opcoes), decisao))

    avaliados.sort(key=_por_prioridade)
    marcados = []
    for ordem, e in enumerate(avaliados, start=1):
        cliente = e.pedido.customer_id
        marcada = replace(_marcar(e, regras), ordem_valor=ordem)
        if marcada.acao_envio:
            reenvio, barrado = liberacao.reenvio_confirmado(e.pedido, por_cliente[cliente], premissas, regras)
            marcada = replace(marcada, reenvio=reenvio, impedimento_reenvio=barrado)
        marcados.append(marcada)
    return organizar(_distribuir_no_teto(marcados, regras))


def _fora_da_fila(e: Excecao) -> bool:
    """Alarme falso é encerrado sem ocupar o time, a não ser que dependa de alguma coisa."""
    return e.pedido.alarme_falso and e.regra_pessoa is None


def _por_prioridade(e: Excecao) -> tuple:
    return (_fora_da_fila(e), e.complexidade, -e.valor_recuperavel, -e.risco.total, e.pedido.data_abertura, e.pedido.order_id)


def organizar(excecoes: Sequence[Excecao], plano: Sequence[tuple[str, int]] = ()) -> list[Excecao]:
    """Ordena o que já está decidido e marcado: valor, reserva, posição e lista do dia.

    `plano` são os tipos de problema e as vagas de cada um, na ordem do agente (ver `services.plano`).
    A ordem sem automação não o usa.
    """
    marcados = [
        replace(e, ordem_valor=ordem, ordem_plano=None)
        for ordem, e in enumerate(sorted(excecoes, key=_por_prioridade), 1)
    ]
    por_valor = na_fila(marcados)
    sem_envio = _intercalar_reserva(por_valor, _reserva_sem_automacao, lambda e: True)
    lugares = {e.pedido.order_id: (lugar, e.reserva_atraso) for lugar, e in enumerate(sem_envio, start=1)}
    if plano:
        por_valor = sorted(_marcar_plano(por_valor, plano), key=_ordem_do_dia)
    com_reserva = []
    for e in _intercalar_reserva(por_valor, entra_na_reserva, lambda e: e.ocupa_vaga):
        lugar, reservado = lugares[e.pedido.order_id]
        com_reserva.append(replace(e, lugar_sem_envio=lugar, reserva_sem_envio=reservado))
    return _numerar(com_reserva) + [e for e in marcados if _fora_da_fila(e)]


def _ordem_do_dia(e: Excecao) -> tuple:
    """O plano do agente primeiro; o resto, pela ordem padrão."""
    return (e.ordem_plano is None, e.ordem_plano or 0, e.ordem_valor)


def _marcar_plano(por_valor: Sequence[Excecao], plano: Sequence[tuple[str, int]]) -> list[Excecao]:
    """Escolhe os primeiros de cada tipo, até as vagas dele, sem contar quem já entra pela reserva de hoje."""
    na_reserva = {e.pedido.order_id for e in _mais_atrasados(por_valor, entra_na_reserva)[:RESERVA_ATRASO_VAGAS]}
    escolhidos: dict[str, int] = {}
    for tipo, vagas in plano:
        do_tipo = [
            e.pedido.order_id
            for e in por_valor
            if e.ocupa_vaga and e.pedido.tipo == tipo and e.pedido.order_id not in na_reserva
        ]
        for order_id in do_tipo[: max(0, vagas)]:
            if len(escolhidos) < CAPACIDADE_DIA - len(na_reserva):
                escolhidos.setdefault(order_id, len(escolhidos) + 1)
    return [replace(e, ordem_plano=escolhidos.get(e.pedido.order_id)) for e in por_valor]


def _marcar(e: Excecao, regras: Regras) -> Excecao:
    """Separa o que o agente faz sozinho. Vem antes da reserva, que não vale para o que já saiu."""
    acao = e.decisao.acao
    if e.pedido.alarme_falso:
        return e
    if acao in REQUER_APROVACAO:
        impedimento = liberacao.impedimento(e.pedido, e.opcao, regras)
        return replace(
            e,
            liberado=impedimento is None,
            regra_pessoa=impedimento,
            outra_impressora=liberacao.outra_impressora(e.pedido, acao, regras),
        )
    situacao = envio_automatico.classificar(e.pedido, acao, e.valor_recuperavel)
    return replace(
        e,
        envio_automatico=situacao == "enviado",
        vai_para_pessoa=situacao == "esperando",
        nao_enviado=situacao == "nao_enviado",
        acao_envio=acao if situacao in ("enviado", "esperando") else None,
        regra_pessoa="atraso_longo_sem_valor" if situacao is None else None,
    )


def _distribuir_no_teto(por_valor: Sequence[Excecao], regras: Regras) -> list[Excecao]:
    """Dá o dia de cada liberado, das ações que mais recuperam para as que menos recuperam."""
    liberadas = [e for e in por_valor if e.liberado]
    dias = liberacao.dias_no_teto([e.custo_acao for e in liberadas], regras.teto_por_dia)
    dia_de = {e.pedido.order_id: dia for e, dia in zip(liberadas, dias, strict=True)}
    return [replace(e, dia_liberacao=dia_de.get(e.pedido.order_id)) for e in por_valor]


def _reserva_sem_automacao(e: Excecao) -> bool:
    """Quem pode usar uma vaga reservada quando o time trata tudo o que não era mensagem automática."""
    return (
        envio_automatico.atraso_longo_sem_entrega(e.pedido)
        and not e.pedido.alarme_falso
        and not e.envio_automatico
    )


def entra_na_reserva(e: Excecao) -> bool:
    """Quem pode usar uma vaga reservada, mesmo sem valor a recuperar."""
    return _reserva_sem_automacao(e) and e.ocupa_vaga


def atender_um_dia(espera: Sequence[Excecao]) -> tuple[list[Excecao], list[Excecao]]:
    """Um dia do time sobre o que depende de pessoa, na mesma ordem da fila: a reserva, o plano e o valor.

    Devolve os tratados e os que sobram. Serve à simulação, em que casos acompanhados voltam.
    """
    por_valor = sorted(espera, key=_ordem_do_dia)
    atrasados = lambda e: envio_automatico.atraso_longo_sem_entrega(e.pedido)
    ordem = _intercalar_reserva(por_valor, atrasados, lambda e: True)
    return ordem[:CAPACIDADE_DIA], ordem[CAPACIDADE_DIA:]


def _mais_atrasados(casos: Sequence[Excecao], reservavel: Callable[[Excecao], bool]) -> list[Excecao]:
    return sorted(
        filter(reservavel, casos), key=lambda e: (-e.pedido.dias_atraso, -e.valor_recuperavel, e.ordem_valor)
    )


def _intercalar_reserva(
    por_valor: Sequence[Excecao],
    reservavel: Callable[[Excecao], bool],
    ocupa_vaga: Callable[[Excecao], bool],
) -> list[Excecao]:
    """Ordena um dia de trabalho de cada vez: a reserva dos maiores atrasos e depois o valor.

    Recebe a fila por valor, que desempata a reserva. Quem não ocupa vaga não encerra o dia, e a
    vaga que a reserva não usa fica para a fila por valor.
    """
    atrasados = _mais_atrasados(por_valor, reservavel)
    colocados: set[str] = set()
    reserva = (e for e in atrasados if e.pedido.order_id not in colocados)
    demais = (e for e in por_valor if e.pedido.order_id not in colocados)
    ordem: list[Excecao] = []

    def colocar(e: Excecao, da_reserva: bool) -> None:
        colocados.add(e.pedido.order_id)
        ordem.append(replace(e, reserva_atraso=da_reserva))

    while len(ordem) < len(por_valor):
        vagas = CAPACIDADE_DIA
        for e in islice(reserva, min(RESERVA_ATRASO_VAGAS, vagas)):
            colocar(e, True)
            vagas -= 1
        while vagas and (e := next(demais, None)):
            colocar(e, False)
            vagas -= ocupa_vaga(e)
    return ordem


def _numerar(ordenadas: Sequence[Excecao]) -> list[Excecao]:
    """Dá a posição e marca a lista do dia do time."""
    fila, do_time_ate_aqui = [], 0
    for posicao, e in enumerate(ordenadas, start=1):
        do_time_ate_aqui += e.ocupa_vaga
        tratar_hoje = e.ocupa_vaga and do_time_ate_aqui <= CAPACIDADE_DIA
        fila.append(replace(e, posicao=posicao, tratar_hoje=tratar_hoje))
    return fila


def na_fila(excecoes: Sequence[Excecao]) -> list[Excecao]:
    """Tudo menos os alarmes falsos já encerrados."""
    return [e for e in excecoes if not _fora_da_fila(e)]


def sem_reserva(excecoes: Sequence[Excecao], com_plano: bool = False) -> list[Excecao]:
    """A fila sem a reserva, para medir o que ela custa. `com_plano` mantém o plano do agente na frente."""
    return sorted(na_fila(excecoes), key=_ordem_do_dia if com_plano else lambda e: e.ordem_valor)


def ordem_sem_envio(excecoes: Sequence[Excecao]) -> list[Excecao]:
    """A nossa ordem quando o time trata tudo: cada dia tem 150 tratativas, com a sua reserva.

    É a base dos números sem automação, que não dependem do que as regras liberam.
    """
    ordenadas = sorted(na_fila(excecoes), key=lambda e: e.lugar_sem_envio)
    return [replace(e, reserva_atraso=e.reserva_sem_envio) for e in ordenadas]


def por_ordem_de_chegada(excecoes: Sequence[Excecao]) -> list[Excecao]:
    return sorted(na_fila(excecoes), key=lambda e: (e.pedido.data_abertura, e.pedido.order_id))


def por_valor_pago(excecoes: Sequence[Excecao]) -> list[Excecao]:
    return sorted(na_fila(excecoes), key=lambda e: (-e.pedido.valor, e.pedido.order_id))


def enviados(excecoes: Sequence[Excecao]) -> list[Excecao]:
    return [e for e in excecoes if e.envio_automatico]


def para_pessoa(excecoes: Sequence[Excecao]) -> list[Excecao]:
    return [e for e in excecoes if e.vai_para_pessoa]


def liberados(excecoes: Sequence[Excecao]) -> list[Excecao]:
    """O que sai sem aprovação, na ordem do teto: dia e, nele, maior valor."""
    return sorted((e for e in excecoes if e.liberado), key=lambda e: (e.dia_liberacao, e.ordem_valor))


def automaticos(excecoes: Sequence[Excecao], ate_dia: int = 1) -> list[Excecao]:
    """O que o agente faz sozinho: as mensagens, hoje, e o que coube no teto até o dia pedido."""
    return enviados(excecoes) + [e for e in liberados(excecoes) if e.dia_liberacao <= ate_dia]


def precisam_de_pessoa(excecoes: Sequence[Excecao]) -> list[Excecao]:
    """O que depende de uma pessoa logo de saída: o agente não faz nem acompanha."""
    return [e for e in na_fila(excecoes) if e.ocupa_vaga]


def precisavam_antes(excecoes: Sequence[Excecao]) -> list[Excecao]:
    """O mesmo sem as regras de liberação: só saíam as mensagens com valor a recuperar."""
    return [
        e for e in na_fila(excecoes) if not (e.decisao.acao in STATUS_DE_ESPERA and e.valor_recuperavel > 0)
    ]


def do_time(ordenadas: Sequence[Excecao]) -> list[Excecao]:
    """O que o time trata num dia, na ordem recebida, sem o que não ocupa vaga."""
    return [e for e in ordenadas if e.ocupa_vaga][:CAPACIDADE_DIA]


def dependem_de_pessoa(excecoes: Sequence[Excecao]) -> list[Excecao]:
    """A lista do dia do time: só o que precisa de pessoa."""
    return [e for e in excecoes if e.tratar_hoje]


def somar_recuperavel(excecoes: Sequence[Excecao]) -> float:
    return round(sum(e.valor_recuperavel for e in excecoes), 2)


def comparar_hoje(excecoes: Sequence[Excecao]) -> dict[str, float]:
    nossa = somar_recuperavel(ordem_sem_envio(excecoes)[:CAPACIDADE_DIA])
    chegada = somar_recuperavel(por_ordem_de_chegada(excecoes)[:CAPACIDADE_DIA])
    return {"nossa_fila": nossa, "ordem_chegada": chegada, "ganho": round(nossa - chegada, 2)}


def comparar_com_envio(excecoes: Sequence[Excecao]) -> dict[str, float]:
    """A mesma automação nas duas ordens, mais um dia do time em cada uma."""
    do_agente = automaticos(na_fila(excecoes))
    return {
        "nossa_fila_com_envio": somar_recuperavel(do_agente + do_time(na_fila(excecoes))),
        "ordem_chegada_com_envio": somar_recuperavel(do_agente + do_time(por_ordem_de_chegada(excecoes))),
    }


def curva(excecoes: Sequence[Excecao]) -> list[dict[str, float]]:
    """Um ponto por dia de trabalho, com pedidos e valores acumulados."""
    nossa = ordem_sem_envio(excecoes)
    chegada = por_ordem_de_chegada(excecoes)
    restante = [e for e in na_fila(excecoes) if e.ocupa_vaga]
    pontos = []
    for dia in range(1, math.ceil(len(nossa) / CAPACIDADE_DIA) + 1):
        tratados = min(dia * CAPACIDADE_DIA, len(nossa))
        pontos.append({
            "dia": dia,
            "pedidos": tratados,
            "nossa_fila": somar_recuperavel(nossa[:tratados]),
            "ordem_chegada": somar_recuperavel(chegada[:tratados]),
            "nossa_fila_com_envio": somar_recuperavel(
                automaticos(na_fila(excecoes), dia) + restante[: dia * CAPACIDADE_DIA]
            ),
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
        opcoes = trocar_custo(
            avaliar_opcoes(e.pedido, risco, premissas), e.decisao.acao, e.custo_acao, risco, premissas
        )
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
