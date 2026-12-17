"""Transforma a fila calculada nas respostas descritas em docs/api.md."""

import math
import unicodedata
from collections import Counter
from collections.abc import Callable, Sequence

import envio_automatico
import rotulos
from causas import alerta_do_pedido, causa_do_pedido
from decisao import REQUER_APROVACAO, ROTULOS
from fila import (
    Excecao,
    comparar_hoje,
    curva,
    do_time,
    enviados,
    motivo,
    na_fila,
    para_pessoa,
    por_ordem_de_chegada,
    por_valor_pago,
    somar_recuperavel,
    testar_cenarios,
)
from prazos import HOJE
from premissas import CAPACIDADE_DIA, MINUTOS_POR_TRATATIVA, STATUS_DE_ESPERA
from risco import alto_valor

# (código, rótulo, até quantos dias úteis de atraso)
FAIXAS_DE_ATRASO = [
    ("sem_atraso", "Sem atraso", 0),
    ("de_1_a_2", "1 a 2 dias úteis", 2),
    ("de_3_a_5", "3 a 5 dias úteis", 5),
    ("de_6_a_10", "6 a 10 dias úteis", 10),
    ("mais_de_10", "Mais de 10 dias úteis", math.inf),
]

ROTULOS_FILTRO = {"tipo": rotulos.TIPOS, "status": rotulos.STATUS, "decisao": ROTULOS}

CAMPOS_FILTRO: dict[str, Callable[[Excecao], str]] = {
    "tipo": lambda e: e.pedido.tipo,
    "status": lambda e: e.pedido.status,
    "marca": lambda e: e.pedido.marca,
    "transportadora": lambda e: e.pedido.transportadora,
    "uf": lambda e: e.pedido.uf,
    "decisao": lambda e: e.decisao.acao,
}
CAMPOS_ORDEM: dict[str, Callable[[Excecao], object]] = {
    "posicao": lambda e: e.posicao or 0,
    "valor_em_risco": lambda e: e.risco.total,
    "valor_recuperavel": lambda e: e.valor_recuperavel,
    "valor": lambda e: e.pedido.valor,
    "data_abertura": lambda e: e.pedido.data_abertura,
    "dias_atraso": lambda e: e.pedido.dias_atraso,
}


def _requer_aprovacao(e: Excecao) -> bool:
    return e.decisao.acao in REQUER_APROVACAO


def _somar_risco(excecoes: Sequence[Excecao]) -> float:
    return round(sum(e.risco.total for e in excecoes), 2)


def _somar_valor_pago(excecoes: Sequence[Excecao]) -> float:
    return round(sum(e.pedido.valor for e in excecoes), 2)


def sem_acento(texto: str) -> str:
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(letra for letra in decomposto if not unicodedata.combining(letra)).casefold()


def resumo(fila: Sequence[Excecao]) -> dict:
    com_posicao = na_fila(fila)
    nossa = com_posicao[:CAPACIDADE_DIA]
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
        "aguardando_aprovacao": sum(_requer_aprovacao(e) for e in fila),
        "hoje": {
            "pedidos": len(nossa),
            "recuperavel_nossa_fila": hoje["nossa_fila"],
            "recuperavel_ordem_chegada": hoje["ordem_chegada"],
            "ganho": hoje["ganho"],
            "recuperavel_por_valor_pago": somar_recuperavel(por_valor_pago(fila)[:CAPACIDADE_DIA]),
            "custo_acoes": round(sum(e.custo_acao for e in nossa), 2),
            "valor_pago_nossa_fila": _somar_valor_pago(nossa),
            "valor_pago_ordem_chegada": _somar_valor_pago(chegada),
            "requer_aprovacao": sum(_requer_aprovacao(e) for e in nossa),
        },
        "faixa_hoje": {"minimo": min(cenarios), "maximo": max(cenarios)},
        "envio_automatico": _resumo_do_envio(com_posicao, hoje["nossa_fila"]),
    }


def _resumo_do_envio(com_posicao: Sequence[Excecao], recuperavel_sem_envio: float) -> dict:
    automaticos = enviados(com_posicao)
    time = do_time(com_posicao)
    recuperavel_hoje = somar_recuperavel(automaticos + time)
    tratativas = len(automaticos) + len(time)
    return {
        "enviados": len(automaticos),
        "para_pessoa": len(para_pessoa(com_posicao)),
        "recuperavel_automatico": somar_recuperavel(automaticos),
        "recuperavel_time": somar_recuperavel(time),
        "recuperavel_hoje": recuperavel_hoje,
        "ganho_sobre_sem_envio": round(recuperavel_hoje - recuperavel_sem_envio, 2),
        "tratativas_hoje": tratativas,
        "requer_aprovacao_time": sum(_requer_aprovacao(e) for e in time),
        "dias_de_fila": round((len(com_posicao) - len(automaticos)) / CAPACIDADE_DIA, 1),
        "minutos_por_tratativa": round(len(time) * MINUTOS_POR_TRATATIVA / max(1, tratativas), 1),
    }


def item(e: Excecao) -> dict:
    p = e.pedido
    causa = causa_do_pedido(p)
    return {
        "order_id": p.order_id,
        "posicao": e.posicao,
        "tratar_hoje": e.tratar_hoje,
        "marca": p.marca,
        "produto": p.produto,
        "valor": p.valor,
        "tipo": p.tipo,
        "status": p.status,
        "transportadora": p.transportadora,
        "uf": p.uf,
        "cidade": p.cidade,
        "data_abertura": p.data_abertura.isoformat(),
        "dias_atraso": p.dias_atraso,
        "alarme_falso": p.alarme_falso,
        "valor_em_risco": e.risco.total,
        "valor_recuperavel": e.valor_recuperavel,
        "custo_acao": e.custo_acao,
        "causa_provavel": {"codigo": causa.codigo, "titulo": causa.titulo} if causa else None,
        "decisao": e.decisao.acao,
        "origem": e.decisao.origem,
        "requer_aprovacao": _requer_aprovacao(e),
        "motivo": motivo(e),
        "envio_automatico": e.envio_automatico,
        "para_pessoa_motivo": e.para_pessoa_motivo,
    }


def detalhe(e: Excecao, investigacao: dict | None = None) -> dict:
    p = e.pedido
    return {
        **item(e),
        "data_pedido": p.data_pedido.isoformat(),
        "data_prometida_sistema": p.prometida_sistema.isoformat(),
        "data_prometida_correta": p.prometida_correta.isoformat(),
        "data_entrega": p.data_entrega.isoformat() if p.data_entrega else None,
        "qtd_itens": p.qtd_itens,
        "brinde": p.brinde,
        "cd": p.cd,
        "turno": p.turno,
        "maquina": p.maquina,
        "lote": p.lote,
        "cliente": {
            "n_pedidos": p.cliente.n_pedidos,
            "receita_acumulada": p.cliente.receita_acumulada,
            "alto_valor": alto_valor(p.cliente),
        },
        "composicao_risco": [
            {"codigo": "cancelamento", "rotulo": "Cancelamento e reembolso", "valor": e.risco.cancelamento},
            {"codigo": "reenvio", "rotulo": "Reenvio", "valor": e.risco.reenvio},
            {"codigo": "atendimento", "rotulo": "Contato de atendimento", "valor": e.risco.atendimento},
            {"codigo": "recompra", "rotulo": "Perda de recompra", "valor": e.risco.recompra},
        ],
        "alerta": alerta_do_pedido(p),
        "opcoes": [
            {
                "codigo": opcao.acao,
                "rotulo": ROTULOS[opcao.acao],
                "custo": opcao.custo,
                "valor_recuperavel": opcao.valor_recuperavel,
                "requer_aprovacao": opcao.acao in REQUER_APROVACAO,
            }
            for opcao in e.opcoes
        ],
        "investigacao": investigacao,
        "envio": envio_automatico.mensagem(p, e.acao_envio) if e.envio_automatico else None,
    }


def listar(
    fila: Sequence[Excecao],
    pagina: int = 1,
    por_pagina: int = 25,
    busca: str | None = None,
    filtros: dict[str, str | None] | None = None,
    tratar_hoje: bool | None = None,
    ordenar: str = "posicao",
    direcao: str = "asc",
) -> dict:
    achados = list(fila)
    for campo, valor in (filtros or {}).items():
        if valor:
            achados = [e for e in achados if CAMPOS_FILTRO[campo](e) == valor]
    if tratar_hoje is not None:
        achados = [e for e in achados if e.tratar_hoje == tratar_hoje]
    if busca and busca.strip():
        termo = sem_acento(busca.strip())
        achados = [
            e
            for e in achados
            if any(termo in sem_acento(t) for t in (e.pedido.order_id, e.pedido.produto, e.pedido.cidade))
        ]
    # A fila já vem por posição e a ordenação é estável: a posição desempata.
    achados.sort(key=CAMPOS_ORDEM[ordenar], reverse=direcao == "desc")
    if ordenar == "posicao":  # sem posição vai para o fim nas duas direções
        achados.sort(key=lambda e: e.posicao is None)
    inicio = (pagina - 1) * por_pagina
    return {
        "total": len(achados),
        "pagina": pagina,
        "por_pagina": por_pagina,
        "itens": [item(e) for e in achados[inicio : inicio + por_pagina]],
    }


def faixa_de_atraso(dias: int) -> str:
    return next(codigo for codigo, _, limite in FAIXAS_DE_ATRASO if dias <= limite)


def listar_envios(
    fila: Sequence[Excecao],
    situacao: str = "enviado",
    pagina: int = 1,
    por_pagina: int = 25,
    faixa: str | None = None,
    acao: str | None = None,
) -> dict:
    automaticos = enviados(fila)
    pessoas = para_pessoa(fila)
    grupo = automaticos if situacao == "enviado" else pessoas
    achados = [
        e
        for e in grupo
        if (faixa is None or faixa_de_atraso(e.pedido.dias_atraso) == faixa)
        and (acao is None or e.acao_envio == acao)
    ]
    # A fila já vem por posição e a ordenação é estável: a posição desempata.
    achados.sort(key=lambda e: -e.pedido.dias_atraso)
    inicio = (pagina - 1) * por_pagina
    return {
        "total": len(achados),
        "pagina": pagina,
        "por_pagina": por_pagina,
        "enviados": len(automaticos),
        "para_pessoa": len(pessoas),
        "recuperavel_enviados": somar_recuperavel(automaticos),
        "por_faixa": _por_faixa(grupo),
        "por_acao": _por_acao(grupo),
        "itens": [_item_do_envio(e) for e in achados[inicio : inicio + por_pagina]],
    }


def _por_faixa(grupo: Sequence[Excecao]) -> list[dict]:
    contagem = Counter(faixa_de_atraso(e.pedido.dias_atraso) for e in grupo)
    return [
        {"codigo": codigo, "rotulo": rotulo, "quantidade": contagem[codigo]}
        for codigo, rotulo, _ in FAIXAS_DE_ATRASO
    ]


def _por_acao(grupo: Sequence[Excecao]) -> list[dict]:
    contagem = Counter(e.acao_envio for e in grupo)
    linhas = [
        {"codigo": codigo, "rotulo": ROTULOS[codigo], "quantidade": contagem[codigo]}
        for codigo in STATUS_DE_ESPERA
    ]
    return sorted(linhas, key=lambda linha: -linha["quantidade"])


def _item_do_envio(e: Excecao) -> dict:
    p = e.pedido
    texto = envio_automatico.mensagem(p, e.acao_envio) if e.envio_automatico else {}
    return {
        "order_id": p.order_id,
        "posicao": e.posicao,
        "marca": p.marca,
        "tipo": p.tipo,
        "tipo_rotulo": rotulos.TIPOS[p.tipo],
        "acao": e.acao_envio,
        "acao_rotulo": ROTULOS[e.acao_envio],
        "destinatario": envio_automatico.destinatario(e.acao_envio),
        "transportadora": p.transportadora,
        "uf": p.uf,
        "cidade": p.cidade,
        "status": p.status,
        "dias_atraso": p.dias_atraso,
        "faixa_atraso": faixa_de_atraso(p.dias_atraso),
        "valor_recuperavel": e.valor_recuperavel,
        "situacao": "enviado" if e.envio_automatico else "pessoa",
        "motivo": e.para_pessoa_motivo,
        "assunto": texto.get("assunto"),
        "texto": texto.get("texto"),
    }


def filtros(fila: Sequence[Excecao]) -> dict:
    resposta = {}
    for campo, ler in CAMPOS_FILTRO.items():
        nomes = ROTULOS_FILTRO.get(campo, {})
        contagem = Counter(ler(e) for e in fila)
        resposta[campo] = [
            {"codigo": codigo, "rotulo": nomes.get(codigo, codigo), "quantidade": quantidade}
            for codigo, quantidade in sorted(contagem.items(), key=lambda par: (-par[1], par[0]))
        ]
    return resposta


def decisoes(fila: Sequence[Excecao]) -> dict:
    com_aprovacao = sum(_requer_aprovacao(e) for e in fila)
    origem = Counter(e.decisao.origem for e in fila)
    return {
        "por_decisao": _por_decisao(fila),
        "por_tipo": _por_tipo(fila),
        "aprovacao": {"automatica": len(fila) - com_aprovacao, "requer_aprovacao": com_aprovacao},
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
    nossa = Counter(e.pedido.tipo for e in na_fila(fila)[:CAPACIDADE_DIA])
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
    """Um dia de trabalho em cada ordem, sem e com os envios automáticos."""
    automaticos = enviados(na_fila(fila))
    ordens = (
        ("chegada", "Ordem de chegada", por_ordem_de_chegada(fila)),
        ("nossa", "Nossa fila", na_fila(fila)),
    )
    return [
        {
            "ordem": codigo,
            "rotulo": rotulo,
            "sem_envio": _total_do_dia(ordenadas[:CAPACIDADE_DIA]),
            "com_envio": _total_do_dia(automaticos + do_time(ordenadas)),
        }
        for codigo, rotulo, ordenadas in ordens
    ]


def _total_do_dia(tratadas: Sequence[Excecao]) -> dict:
    return {"tratativas": len(tratadas), "recuperavel": somar_recuperavel(tratadas)}
