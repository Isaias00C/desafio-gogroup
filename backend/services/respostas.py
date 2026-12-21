"""Transforma a fila calculada nas respostas descritas em docs/api.md."""

import math
from collections import Counter
from collections.abc import Callable, Mapping, Sequence

from services import analises_na_tela, travas
from services.decisao import REQUER_APROVACAO, ROTULOS, rotulo_da_acao
from services.esforco import NIVEIS
from services.fila import (
    Excecao,
    automaticos,
    comparar_hoje,
    curva,
    dependem_de_pessoa,
    do_time,
    enviados,
    liberados,
    na_fila,
    ordem_sem_envio,
    para_pessoa,
    por_ordem_de_chegada,
    por_valor_pago,
    precisam_de_pessoa,
    precisavam_antes,
    sem_reserva,
    somar_recuperavel,
    testar_cenarios,
)
from services.liberacao import MOTIVOS
from services.prazos import HOJE, somar_dias_uteis
from services.premissas import (
    CAPACIDADE_DIA,
    MINUTOS_POR_TRATATIVA,
    PADRAO,
    QUEDA_RECOMPRA,
    RECEITA_ALTO_VALOR,
    Premissas,
)
from services.regras import Regras, carregar_regras
from services.risco import Opcao, afeta_recompra, alto_valor, chance_de_desistir, chance_de_recompra
from utils import rotulos

MOTIVOS_DA_TELA = {**travas.ROTULOS_DAS_TRAVAS, **MOTIVOS}  # das regras e das travas

# (código, rótulo, até quantos dias úteis de atraso)
FAIXAS_DE_ATRASO = [
    ("sem_atraso", "Sem atraso", 0),
    ("de_1_a_2", "1 a 2 dias úteis", 2),
    ("de_3_a_5", "3 a 5 dias úteis", 5),
    ("de_6_a_10", "6 a 10 dias úteis", 10),
    ("mais_de_10", "Mais de 10 dias úteis", math.inf),
]


def _somar_risco(excecoes: Sequence[Excecao]) -> float:
    return round(sum(e.risco.total for e in excecoes), 2)


def _somar_valor_pago(excecoes: Sequence[Excecao]) -> float:
    return round(sum(e.pedido.valor for e in excecoes), 2)


def resumo(fila: Sequence[Excecao], regras: Regras | None = None) -> dict:
    com_posicao = na_fila(fila)
    nossa = ordem_sem_envio(fila)[:CAPACIDADE_DIA]
    chegada = por_ordem_de_chegada(fila)[:CAPACIDADE_DIA]
    hoje = comparar_hoje(fila)
    cenarios = [cenario["nossa_fila"] for cenario in testar_cenarios(fila)]
    return {
        "data_referencia": HOJE.isoformat(),
        "total_excecoes": len(fila),
        "valor_pago_total": _somar_valor_pago(fila),
        "valor_em_risco": _somar_risco(fila),
        "valor_recuperavel": somar_recuperavel(fila),
        "capacidade_dia": CAPACIDADE_DIA,
        "dias_de_fila": round(len(com_posicao) / CAPACIDADE_DIA, 1),
        "alarmes_falsos": sum(e.pedido.alarme_falso for e in fila),
        "aguardando_aprovacao": sum(e.pede_aprovacao and not e.liberado for e in fila),
        "hoje": {
            "pedidos": len(nossa),
            "recuperavel_nossa_fila": hoje["nossa_fila"],
            "recuperavel_ordem_chegada": hoje["ordem_chegada"],
            "ganho": hoje["ganho"],
            "recuperavel_por_valor_pago": somar_recuperavel(por_valor_pago(fila)[:CAPACIDADE_DIA]),
            "custo_acoes": round(sum(e.custo_acao for e in nossa), 2),
            "valor_pago_nossa_fila": _somar_valor_pago(nossa),
            "valor_pago_ordem_chegada": _somar_valor_pago(chegada),
            "requer_aprovacao": sum(e.requer_aprovacao for e in nossa),
            "reserva_atraso": sum(e.reserva_atraso for e in nossa),
            "custo_reserva_atraso": round(
                somar_recuperavel(sem_reserva(fila)[:CAPACIDADE_DIA]) - hoje["nossa_fila"], 2
            ),
        },
        "faixa_hoje": {"minimo": min(cenarios), "maximo": max(cenarios)},
        "envio_automatico": _resumo_do_envio(com_posicao, hoje["nossa_fila"]),
        "automacao": _resumo_das_regras(com_posicao, regras or carregar_regras()),
    }


def _resumo_do_envio(com_posicao: Sequence[Excecao], recuperavel_sem_envio: float) -> dict:
    """O dia de hoje com automação: as mensagens, o que coube no teto e os 150 do time."""
    mensagens = enviados(com_posicao)
    do_agente = automaticos(com_posicao)
    liberados_hoje = [e for e in do_agente if e.liberado]
    time = do_time(com_posicao)
    recuperavel_hoje = somar_recuperavel(do_agente + time)
    tratativas = len(do_agente) + len(time)
    custo_reserva = somar_recuperavel(do_time(sem_reserva(com_posicao, com_plano=True))) - somar_recuperavel(time)
    fica_para_o_time = sum(e.ocupa_vaga for e in com_posicao)
    return {
        "enviados": len(mensagens),
        "para_pessoa": len(para_pessoa(com_posicao)),
        "recuperavel_em_espera": somar_recuperavel(para_pessoa(com_posicao)),
        "liberados_hoje": len(liberados_hoje),
        "gasto_hoje": _somar_custo(liberados_hoje),
        "recuperavel_liberado_hoje": somar_recuperavel(liberados_hoje),
        "recuperavel_automatico": somar_recuperavel(do_agente),
        "recuperavel_time": somar_recuperavel(time),
        "recuperavel_hoje": recuperavel_hoje,
        "ganho_sobre_sem_envio": round(recuperavel_hoje - recuperavel_sem_envio, 2),
        "tratativas_hoje": tratativas,
        "requer_aprovacao_time": sum(e.pede_aprovacao for e in time),
        "dias_de_fila": round(fica_para_o_time / CAPACIDADE_DIA, 1),
        "minutos_por_tratativa": round(len(time) * MINUTOS_POR_TRATATIVA / max(1, tratativas), 1),
        "por_faixa": _por_faixa(mensagens),
        "custo_reserva_atraso": round(custo_reserva, 2),
    }


def _somar_custo(excecoes: Sequence[Excecao]) -> float:
    return round(sum(e.custo_acao for e in excecoes), 2)


def _resumo_das_regras(com_posicao: Sequence[Excecao], regras: Regras) -> dict:
    """O que as regras fazem com a fila inteira, não só hoje."""
    sem_aprovacao = liberados(com_posicao)
    pessoa = precisam_de_pessoa(com_posicao)
    antes = precisavam_antes(com_posicao)
    return {
        "regras_ok": regras.problema is None,
        "limite_por_acao": regras.limite_por_acao,
        "teto_por_dia": regras.teto_por_dia,
        "liberados": len(sem_aprovacao),
        "gasto": _somar_custo(sem_aprovacao),
        "recuperavel": somar_recuperavel(sem_aprovacao),
        "por_dia": _por_dia_do_teto(sem_aprovacao),
        "enviados_sem_valor": sum(e.valor_recuperavel <= 0 for e in enviados(com_posicao)),
        "nao_enviados": sum(e.nao_enviado for e in com_posicao),
        "outra_impressora": sum(e.outra_impressora for e in com_posicao),
        "precisam_de_pessoa_antes": len(antes),
        "precisam_de_pessoa": len(pessoa),
        "dias_de_trabalho_antes": round(len(antes) / CAPACIDADE_DIA, 1),
        "dias_de_trabalho": round(len(pessoa) / CAPACIDADE_DIA, 1),
        "por_regra": _por_regra(pessoa),
    }


def _data_do_teto(dia: int) -> str:
    """O dia 1 do teto é hoje."""
    return somar_dias_uteis(HOJE, dia - 1).isoformat()


def _por_dia_do_teto(sem_aprovacao: Sequence[Excecao]) -> list[dict]:
    dias: dict[int, list[Excecao]] = {}
    for e in sem_aprovacao:
        dias.setdefault(e.dia_liberacao, []).append(e)
    return [
        {
            "dia": dia,
            "data": _data_do_teto(dia),
            "quantidade": len(grupo),
            "gasto": _somar_custo(grupo),
            "recuperavel": somar_recuperavel(grupo),
        }
        for dia, grupo in sorted(dias.items())
    ]


def _por_regra(pessoa: Sequence[Excecao]) -> list[dict]:
    contagem = Counter(e.regra_pessoa for e in pessoa)
    return [{"codigo": c, "rotulo": MOTIVOS_DA_TELA[c], "quantidade": n} for c, n in contagem.most_common()]


def liberados_sem_aprovacao(
    fila: Sequence[Excecao],
    dia: int | None = None,
    pagina: int = 1,
    por_pagina: int = 50,
    execucoes: Mapping[str, dict] | None = None,
    analises: Mapping[str, dict] | None = None,
) -> dict:
    """O que a regra deixa sair sem aprovação, por dia do teto, com o que a IA já executou na frente."""
    execucoes, analises = execucoes or {}, analises or {}
    todos = liberados(fila)
    achados = [e for e in todos if dia is None or e.dia_liberacao == dia]
    achados.sort(key=lambda e: e.pedido.order_id not in execucoes)  # estável
    feitas = [execucoes.get(e.pedido.order_id) for e in achados]
    inicio = (pagina - 1) * por_pagina
    return {
        "simulado": True,
        "total": len(achados),
        "executados_pela_ia": sum((f or {}).get("resultado") == "enviado" for f in feitas),
        "analisados_ia": sum(e.pedido.order_id in analises for e in achados),
        "pagina": pagina,
        "por_pagina": por_pagina,
        "por_dia": _por_dia_do_teto(todos),
        "itens": [
            {
                "order_id": e.pedido.order_id,
                "dia": e.dia_liberacao,
                "data": _data_do_teto(e.dia_liberacao),
                "acao": e.decisao.acao,
                "acao_rotulo": rotulo_da_acao(e.decisao.acao, e.pedido.tipo),
                "outra_impressora": e.outra_impressora,
                "execucao": execucoes.get(e.pedido.order_id),
                "analise_ia": analises_na_tela.no_item(analises.get(e.pedido.order_id)),
            }
            for e in achados[inicio : inicio + por_pagina]
        ],
    }


def faixa_de_atraso(dias: int) -> str:
    return next(codigo for codigo, _, limite in FAIXAS_DE_ATRASO if dias <= limite)


def _por_faixa(grupo: Sequence[Excecao]) -> list[dict]:
    contagem = Counter(faixa_de_atraso(e.pedido.dias_atraso) for e in grupo)
    return [
        {"codigo": codigo, "rotulo": rotulo, "quantidade": contagem[codigo]}
        for codigo, rotulo, _ in FAIXAS_DE_ATRASO
    ]


def pendencias(
    fila: Sequence[Excecao],
    revisar: Callable[[Excecao], dict | None],
    tipo: str | None = None,
    pagina: int = 1,
    por_pagina: int = 50,
    analises: Mapping[str, dict] | None = None,
) -> dict:
    """O que depende de uma pessoa hoje, na ordem da fila, sem nenhum dado do pedido."""
    analises = analises or {}
    hoje = dependem_de_pessoa(fila)
    aprovar = sum(e.pede_aprovacao for e in hoje)
    achados = [e for e in hoje if tipo is None or _tipo_da_pendencia(e) == tipo]
    inicio = (pagina - 1) * por_pagina
    return {
        "total": len(achados),
        "pagina": pagina,
        "por_pagina": por_pagina,
        "aprovar": aprovar,
        "assumir": len(hoje) - aprovar,
        "por_regra": _por_regra(hoje),
        "analisados_ia": sum(e.pedido.order_id in analises for e in achados),
        "itens": [
            {**_pendencia(e, revisar(e)), "analise_ia": analises_na_tela.no_item(analises.get(e.pedido.order_id))}
            for e in achados[inicio : inicio + por_pagina]
        ],
    }


def _tipo_da_pendencia(e: Excecao) -> str:
    return "aprovar" if e.pede_aprovacao else "assumir"


def _pendencia(e: Excecao, revisao: dict | None) -> dict:
    return {
        "order_id": e.pedido.order_id,
        "tipo": _tipo_da_pendencia(e),
        "acao": e.decisao.acao,
        "acao_rotulo": rotulo_da_acao(e.decisao.acao, e.pedido.tipo),
        "motivo": _motivo_da_pendencia(e),
        "regra": e.regra_pessoa,
        "outra_impressora": e.outra_impressora,
        "reserva_atraso": e.reserva_atraso,
        "do_plano": e.ordem_plano is not None,
        "revisao_ia": revisao,
        "complexidade": NIVEIS[e.complexidade] if e.complexidade_origem else None,
        "complexidade_origem": e.complexidade_origem,
    }


def _motivo_da_pendencia(e: Excecao) -> str:
    """O lugar na fila e o que manda para uma pessoa (a regra ou as travas da IA), sem dado do pedido."""
    lugar = "Está entre os maiores valores recuperáveis de hoje."
    if e.reserva_atraso:
        lugar = "Atraso longo: usa uma vaga reservada, para não ficar para o fim."
    elif e.ordem_plano is not None:
        lugar = "Entrou pelo plano do dia do agente."
    porque = " ".join(MOTIVOS_DA_TELA[c] for c in e.travas_ia or (e.regra_pessoa,))
    if e.pede_aprovacao:
        return f"{lugar} {porque} A ação gasta dinheiro e precisa de aprovação."
    return f"{lugar} {porque} O caso é seu."


def detalhe_da_pendencia(
    fila: Sequence[Excecao],
    order_id: str,
    obter: Callable[[Excecao], dict | None],
    revisar: Callable[[Excecao], dict | None],
    regras: Regras | None = None,
    premissas: Premissas = PADRAO,
    analises: Mapping[str, dict] | None = None,
) -> dict | None:
    """Tudo o que o operador vê ao abrir um caso da lista de hoje. None se o pedido não está nela.

    Os números vêm do cálculo (`risco.py`); a IA, quando investigou, só entra na sugestão.
    """
    e = next((e for e in dependem_de_pessoa(fila) if e.pedido.order_id == order_id), None)
    if e is None:
        return None
    return {
        "order_id": order_id,
        "tipo": _tipo_da_pendencia(e),
        "acao": e.decisao.acao,
        "acao_rotulo": rotulo_da_acao(e.decisao.acao, e.pedido.tipo),
        "posicao": e.posicao,
        "reserva_atraso": e.reserva_atraso,
        "outra_impressora": e.outra_impressora,
        "excecao": _dados_da_excecao(e),
        "cliente": _dados_do_cliente(e, fila),
        "probabilidades": _probabilidades(e, premissas),
        "risco": _dados_do_risco(e),
        "por_que_pessoa": _por_que_pessoa(e, regras or carregar_regras()),
        "opcoes": [_dados_da_opcao(e, o) for o in e.opcoes],
        "outras_excecoes": _outras_do_cliente(e, fila),
        "sugestao": _sugestao(e, obter(e), revisar(e), (analises or {}).get(order_id)),
        "analise_ia": analises_na_tela.no_detalhe((analises or {}).get(order_id)),
    }


def _dados_da_excecao(e: Excecao) -> dict:
    p = e.pedido
    return {
        "tipo": p.tipo,
        "tipo_rotulo": rotulos.TIPOS[p.tipo],
        "status": p.status,
        "status_rotulo": rotulos.STATUS[p.status],
        "produto": p.produto,
        "qtd_itens": p.qtd_itens,
        "valor": p.valor,
        "transportadora": p.transportadora,
        "uf": p.uf,
        "data_prometida": p.prometida_correta.isoformat(),
        "dias_atraso": p.dias_atraso,
        "entregue": p.entregue,
    }


def _dados_do_cliente(e: Excecao, fila: Sequence[Excecao]) -> dict:
    cliente = e.pedido.cliente
    return {
        "customer_id": e.pedido.customer_id,
        "n_pedidos": cliente.n_pedidos,
        "receita_acumulada": cliente.receita_acumulada,
        "alto_valor": alto_valor(cliente),
        "receita_alto_valor": RECEITA_ALTO_VALOR,
        "excecoes_abertas": 1 + len(_outras_do_mesmo_cliente(e, fila)),
    }


def _probabilidades(e: Excecao, premissas: Premissas) -> dict:
    cancelar, origem = chance_de_desistir(e.pedido, premissas)
    recompra = chance_de_recompra(e.pedido.cliente)
    return {
        "cancelar": cancelar,
        "cancelar_origem": origem,  # tabela_de_atraso, entregue (não cancela mais) ou premissa
        "recompra": recompra,
        "recompra_mal_resolvido": round(recompra * QUEDA_RECOMPRA, 4),
        "recompra_entra_no_risco": afeta_recompra(e.pedido),
    }


def _dados_do_risco(e: Excecao) -> dict:
    risco = e.risco
    return {
        "cancelamento": risco.cancelamento,
        "reenvio": risco.reenvio,
        "atendimento": risco.atendimento,
        "recompra": risco.recompra,
        "total": risco.total,
        "valor_recuperavel": e.valor_recuperavel,
    }


def _por_que_pessoa(e: Excecao, regras: Regras) -> dict:
    return {
        "regra": e.regra_pessoa,
        "rotulo": MOTIVOS_DA_TELA[e.regra_pessoa],
        "motivo": _motivo_da_pendencia(e),
        "custo_acao": e.custo_acao,
        "limite_por_acao": regras.limite_por_acao,
        "teto_por_dia": regras.teto_por_dia,
    }


def _dados_da_opcao(e: Excecao, opcao: Opcao) -> dict:
    return {
        "acao": opcao.acao,
        "rotulo": rotulo_da_acao(opcao.acao, e.pedido.tipo),
        "custo": opcao.custo,
        "valor_recuperavel": opcao.valor_recuperavel,
        "escolhida": opcao.acao == e.decisao.acao,
    }


def _outras_do_mesmo_cliente(e: Excecao, fila: Sequence[Excecao]) -> list[Excecao]:
    """As outras exceções abertas do cliente, na ordem da fila. Alarme falso não conta como aberta."""
    return [
        outra
        for outra in fila
        if outra.pedido.customer_id == e.pedido.customer_id
        and outra.pedido.order_id != e.pedido.order_id
        and not outra.pedido.alarme_falso
    ]


def _outras_do_cliente(e: Excecao, fila: Sequence[Excecao]) -> list[dict]:
    return [
        {
            "order_id": outra.pedido.order_id,
            "tipo": outra.pedido.tipo,
            "tipo_rotulo": rotulos.TIPOS[outra.pedido.tipo],
            "dias_atraso": outra.pedido.dias_atraso,
            "valor": outra.pedido.valor,
            "acao": outra.decisao.acao,
            "acao_rotulo": rotulo_da_acao(outra.decisao.acao, outra.pedido.tipo),
            "na_lista_de_hoje": outra.tratar_hoje,
        }
        for outra in _outras_do_mesmo_cliente(e, fila)
    ]


def _sugestao(e: Excecao, guardada: dict | None, revisao: dict | None, analise: dict | None) -> dict:
    """A regra sempre sugere. Com investigação vigente, a sugestão é a dela; com a análise, a da análise."""
    if analise and analise["acao"]:
        mensagem = analise["mensagem"]
        return {
            "acao": e.decisao.acao,
            "acao_rotulo": rotulo_da_acao(e.decisao.acao, e.pedido.tipo),
            "justificativa": e.decisao.justificativa,
            "origem": "ia",
            "passou_para_pessoa": False,
            "revisao_ia": None,
            "mensagem": dict(mensagem) if mensagem else None,
        }
    if guardada is None:
        return {
            "acao": e.decisao.acao,
            "acao_rotulo": rotulo_da_acao(e.decisao.acao, e.pedido.tipo),
            "justificativa": e.decisao.justificativa,
            "origem": "regra",
            "passou_para_pessoa": False,
            "revisao_ia": None,
            "mensagem": None,
        }
    return {
        "acao": guardada["decisao"],
        "acao_rotulo": rotulo_da_acao(guardada["decisao"], e.pedido.tipo),
        "justificativa": guardada["justificativa"],
        "origem": "ia",
        "passou_para_pessoa": False,
        "revisao_ia": revisao,
        "mensagem": dict(guardada["mensagem"]),
    }


def decisoes(fila: Sequence[Excecao]) -> dict:
    liberadas = sum(e.liberado for e in fila)
    com_aprovacao = sum(e.pede_aprovacao and not e.liberado for e in fila)
    origem = Counter(e.decisao.origem for e in fila)
    return {
        "por_decisao": _por_decisao(fila),
        "por_tipo": _por_tipo(fila),
        "aprovacao": {
            "automatica": len(fila) - com_aprovacao - liberadas,
            "requer_aprovacao": com_aprovacao,
            "liberada_pela_regra": liberadas,
        },
        "origem": {"regra": origem["regra"], "ia": origem["ia"]},
    }


def _por_decisao(fila: Sequence[Excecao]) -> list[dict]:
    linhas = []
    for codigo, rotulo in ROTULOS.items():
        grupo = [e for e in fila if e.decisao.acao == codigo]
        linhas.append({
            "codigo": codigo,
            "rotulo": rotulo,
            "requer_aprovacao": codigo in REQUER_APROVACAO,
            "quantidade": len(grupo),
            "sem_aprovacao": sum(e.liberado for e in grupo),
            "valor_em_risco": _somar_risco(grupo),
            "valor_recuperavel": somar_recuperavel(grupo),
        })
    return sorted(linhas, key=lambda linha: -linha["quantidade"])


def _por_tipo(fila: Sequence[Excecao]) -> list[dict]:
    contagem: dict[str, Counter[str]] = {}
    for e in fila:
        contagem.setdefault(e.pedido.tipo, Counter())[e.decisao.acao] += 1
    return [
        {
            "tipo": tipo,
            "rotulo": rotulos.TIPOS[tipo],
            "decisoes": [{"codigo": codigo, "quantidade": n} for codigo, n in acoes.most_common()],
        }
        for tipo, acoes in sorted(contagem.items(), key=lambda par: -par[1].total())
    ]


def impacto(fila: Sequence[Excecao]) -> dict:
    nossa = Counter(e.pedido.tipo for e in ordem_sem_envio(fila)[:CAPACIDADE_DIA])
    chegada = Counter(e.pedido.tipo for e in por_ordem_de_chegada(fila)[:CAPACIDADE_DIA])
    por_tipo = [
        {"tipo": tipo, "rotulo": rotulo, "nossa_fila": nossa[tipo], "ordem_chegada": chegada[tipo]}
        for tipo, rotulo in rotulos.TIPOS.items()
    ]
    por_tipo.sort(key=lambda linha: (-linha["nossa_fila"], -linha["ordem_chegada"]))
    return {
        "curva": curva(fila),
        "hoje_por_tipo": por_tipo,
        "cenarios": testar_cenarios(fila),
        "comparacao": _comparar_ordens(fila),
    }


def _comparar_ordens(fila: Sequence[Excecao]) -> list[dict]:
    """Um dia de trabalho em cada ordem, sem e com a mesma automação nas duas."""
    do_agente = automaticos(na_fila(fila))
    chegada = por_ordem_de_chegada(fila)
    ordens = (  # (código, rótulo, ordem sem automação, ordem com automação)
        ("chegada", "Ordem de chegada", chegada, chegada),
        ("nossa", "Nossa fila", ordem_sem_envio(fila), na_fila(fila)),
    )
    return [
        {
            "ordem": codigo,
            "rotulo": rotulo,
            "sem_envio": _total_do_dia(sem[:CAPACIDADE_DIA]),
            "com_envio": _total_do_dia(do_agente + do_time(com)),
        }
        for codigo, rotulo, sem, com in ordens
    ]


def _total_do_dia(tratadas: Sequence[Excecao]) -> dict:
    return {"tratativas": len(tratadas), "recuperavel": somar_recuperavel(tratadas)}
