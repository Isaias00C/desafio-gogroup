"""O que o agente de IA pode consultar sobre um pedido.

Cada consulta devolve só o necessário e nunca o customer_id. Os valores em reais já vão
formatados, para o modelo copiar e para o código conferir se o que ele citou existe.
"""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from statistics import median_low

import rotulos
from causas import DE_PROCESSO, alerta_do_pedido, causa_do_pedido
from dados import Pedido, Rotas
from decisao import REQUER_APROVACAO, reais
from fatos import descrever
from fila import Excecao
from prazos import HOJE
from risco import alto_valor


O_QUE_E = {
    "atraso_entrega": "O pedido passou da data prometida ou foi aberto como atrasado.",
    "extravio": "A transportadora perdeu o pedido; ele não vai chegar.",
    "rastreio_parado": "O pedido saiu e o rastreio deixou de ser atualizado.",
    "devolvido_transportadora": "O pedido não foi entregue e voltou. O motivo da devolução não está nos dados.",
    "avaria_transporte": "O pedido chegou danificado pelo transporte.",
    "vazamento_produto": "O pedido chegou e um produto vazou.",
    "item_faltante": "O pedido chegou sem um dos itens ou sem o brinde. Os dados não dizem qual faltou.",
    "falha_personalizacao": "A personalização saiu errada na produção e o pedido não foi enviado.",
    "pagamento_pendente": "O cliente fez o pedido e o pagamento não foi confirmado. O pedido não foi enviado.",
    "ruptura_pos_venda": "O produto foi vendido sem haver estoque. O pedido não foi enviado.",
    "endereco_divergente": "O endereço tem dados que não batem e o pedido está parado até a correção.",
}
EFEITO_DA_ACAO = {
    "encerrar_alarme_falso": "Fecha a exceção: não há atraso real.",
    "cobrar_transportadora": "Pede à transportadora a localização e a entrega do pedido.",
    "avisar_cliente": "Informa o cliente da situação e ouve o que ele prefere.",
    "confirmar_endereco": "Pede ao cliente o endereço correto e completo.",
    "lembrar_pagamento": "Lembra o cliente de concluir o pagamento, se ainda quiser o pedido.",
    "reenviar": "Manda de novo o produto, ou só o item com problema.",
    "refazer_personalizacao": "Produz de novo o item personalizado e envia.",
    "reembolsar": "Devolve o valor pago, ou o do item com problema.",
}


@dataclass(frozen=True)
class Operacao:
    """Tudo o que foi carregado e calculado: a fila e as condições das transportadoras."""

    excecoes: tuple[Excecao, ...]
    rotas: Rotas


@dataclass(frozen=True)
class Resultado:
    dados: dict
    resumo: str  # frase para a tela, escrita pelo código


def _data(dia) -> str | None:
    return dia.strftime("%d/%m/%Y") if dia else None


def _vezes(quantidade: int, singular: str, plural: str) -> str:
    return f"{quantidade} {singular if quantidade == 1 else plural}"


def orientar_mensagem(pedido: Pedido, acao: str) -> str:
    if acao in REQUER_APROVACAO:
        return (
            "Ao cliente. Reconheça o problema e peça desculpas. Diga que a solução está em análise e que a resposta "
            "virá por esta conversa. Peça para confirmar se o endereço de entrega cadastrado continua o mesmo. A ação "
            "ainda depende de aprovação: não diga qual é a solução nem use palavras como reenvio, enviar, reembolso, "
            "troca, refazer ou novo produto, também no assunto."
        )
    if acao == "avisar_cliente" and pedido.tipo == "ruptura_pos_venda":
        return (
            "Ao cliente. Diga que o produto está sem estoque e que por isso o pedido não foi enviado. Peça desculpas "
            "e pergunte se ele prefere escolher outro produto, esperar a reposição ou cancelar o pedido."
        )
    return {
        "avisar_cliente": (
            "Ao cliente. Reconheça que o pedido chegou depois do prazo, peça desculpas e pergunte se está tudo certo "
            "com o que ele recebeu."
        ),
        "confirmar_endereco": (
            "Ao cliente. Diga que o endereço do pedido tem dados que não conferem e que a entrega está parada. Peça o "
            "endereço completo: rua, número, complemento, bairro, cidade, estado e CEP."
        ),
        "lembrar_pagamento": (
            "Ao cliente. Diga que o pagamento do pedido ainda não foi confirmado. Convide a concluir o pagamento, se "
            "ainda quiser o pedido, e a responder se já tiver pago."
        ),
        "cobrar_transportadora": (
            "À transportadora. Informe o atraso, se houver, e peça a localização atual, o motivo da parada e a "
            "previsão de entrega."
        ),
        "encerrar_alarme_falso": "Ao cd. Nota interna curta: a exceção pode ser encerrada, e por quê.",
    }[acao]


def consultar_pedido(excecao: Excecao, operacao: Operacao) -> Resultado:
    p = excecao.pedido
    dias_aberto = (HOJE - p.data_abertura).days
    situacao = f"entregue em {_data(p.data_entrega)}" if p.entregue else "ainda não entregue"
    return Resultado(
        {
            "order_id": p.order_id,
            "fatos_conferidos": descrever(p),
            "problema": rotulos.TIPOS[p.tipo],
            "o_que_significa": O_QUE_E[p.tipo],
            "status": rotulos.STATUS[p.status],
            "marca": p.marca,
            "produto": p.produto,
            "valor_do_pedido": reais(p.valor),
            "quantidade_itens": p.qtd_itens,
            "tinha_brinde": p.brinde,
            "data_pedido": _data(p.data_pedido),
            "transportadora": p.transportadora,
            "uf": p.uf,
            "cd": p.cd,
            "turno": p.turno,
            "impressora": p.maquina,
            "lote": p.lote,
            "observacao": (
                "O status diz com quem está o próximo passo; não há registro do que já foi feito. "
                "Não se sabe quando o problema começou, só quando foi registrado."
            ),
        },
        f"Pedido {situacao}, {_vezes(p.dias_atraso, 'dia útil', 'dias úteis')} de atraso, "
        f"exceção aberta há {_vezes(dias_aberto, 'dia', 'dias')}",
    )


def consultar_cliente(excecao: Excecao, operacao: Operacao) -> Resultado:
    p = excecao.pedido
    c = p.cliente
    outras = [
        e.pedido
        for e in operacao.excecoes
        if e.pedido.customer_id == p.customer_id and e.pedido.order_id != p.order_id
    ]
    return Resultado(
        {
            "pedidos_feitos": c.n_pedidos,
            "receita_acumulada": reais(c.receita_acumulada),
            "ticket_medio": reais(c.receita_acumulada / max(1, c.n_pedidos)),
            "cliente_de_alto_valor": (
                "sim, pela receita acumulada acima de R$ 1.500,00" if alto_valor(c) else "não"
            ),
            "contatos_com_atendimento_em_12_meses": c.contatos_12_meses,
            "quantidade_de_outras_excecoes_abertas": len(outras),
            "outras_excecoes_abertas": [
                {
                    "problema": rotulos.TIPOS[o.tipo],
                    "status": rotulos.STATUS[o.status],
                    "registrado_em": _data(o.data_abertura),
                }
                for o in outras
            ],
        },
        f"{_vezes(c.n_pedidos, 'pedido', 'pedidos')} e {reais(c.receita_acumulada)} de receita, com "
        f"{_vezes(len(outras), 'outra exceção aberta', 'outras exceções abertas')}",
    )


def consultar_transportadora(excecao: Excecao, operacao: Operacao) -> Resultado:
    p = excecao.pedido
    rota = operacao.rotas[p.transportadora, p.uf]
    na_rota = Counter(
        e.pedido.tipo
        for e in operacao.excecoes
        if (e.pedido.transportadora, e.pedido.uf) == (p.transportadora, p.uf) and not e.pedido.alarme_falso
    )
    tipos_de_transporte = ("atraso_entrega", "rastreio_parado", "extravio", "avaria_transporte")

    return Resultado(
        {
            "transportadora": p.transportadora,
            "uf": p.uf,
            "prazo_contratado_dias_uteis": rota.sla_dias_uteis,
            "frete_medio": reais(rota.frete),
            "excecoes_reais_nesta_rota": {rotulos.TIPOS[t]: na_rota[t] for t in tipos_de_transporte},
            "alternativas_no_estado": [
                {
                    "transportadora": nome,
                    "prazo_dias_uteis": r.sla_dias_uteis,
                    "frete_medio": reais(r.frete),
                }
                for (nome, uf), r in operacao.rotas.items()
                if uf == p.uf and nome != p.transportadora
            ],
            "observacao": "Só há contagem de problemas, sem o total de envios: não calcule taxa de falha.",
        },
        f"{p.transportadora} em {p.uf}: prazo de {_vezes(rota.sla_dias_uteis, 'dia útil', 'dias úteis')} "
        f"e frete médio de {reais(rota.frete)}",
    )


def buscar_casos_parecidos(excecao: Excecao, operacao: Operacao) -> Resultado:
    p = excecao.pedido
    mesmo_tipo = [
        e.pedido
        for e in operacao.excecoes
        if e.pedido.tipo == p.tipo
        and e.pedido.alarme_falso == p.alarme_falso
        and e.pedido.order_id != p.order_id
    ]
    na_rota = sum(o.transportadora == p.transportadora and o.uf == p.uf for o in mesmo_tipo)
    mesmo_produto = sum(o.sku == p.sku for o in mesmo_tipo)
    dias = [(HOJE - o.data_abertura).days for o in mesmo_tipo]
    return Resultado(
        {
            "casos_do_mesmo_tipo": len(mesmo_tipo),
            "na_mesma_transportadora_e_estado": na_rota,
            "com_o_mesmo_produto": mesmo_produto,
            "com_o_mesmo_produto_e_lote": sum(o.sku == p.sku and o.lote == p.lote for o in mesmo_tipo),
            "no_mesmo_cd_e_turno": sum(o.cd == p.cd and o.turno == p.turno for o in mesmo_tipo),
            "por_status": dict(Counter(rotulos.STATUS[o.status] for o in mesmo_tipo)),
            "mediana_de_dias_em_aberto": median_low(dias) if dias else None,
        },
        f"{_vezes(len(mesmo_tipo), 'outro caso', 'outros casos')} do mesmo tipo, {na_rota} na mesma "
        f"transportadora e estado e {mesmo_produto} com o mesmo produto",
    )


def investigar_causa(excecao: Excecao, operacao: Operacao) -> Resultado:
    p = excecao.pedido
    alerta = alerta_do_pedido(p)
    causa = causa_do_pedido(p)
    if causa is None:
        do_tipo = next((c for c in DE_PROCESSO if c.universo(p)), None)
        nota = f"Este pedido não segue o padrão do tipo ({do_tipo.titulo})." if do_tipo else "O tipo não tem padrão."
        return Resultado(
            {"causa_provavel": None, "observacao": nota, "cuidado_ao_agir": alerta},
            "Sem causa de processo identificada para este pedido",
        )
    universo = [e for e in operacao.excecoes if causa.universo(e.pedido)]
    casos = sum(causa.padrao(e.pedido) for e in universo)
    return Resultado(
        {
            "causa_provavel": causa.titulo,
            "casos_com_este_padrao": casos,
            "total_de_casos_do_tipo": len(universo),
            "correcao_do_processo": causa.acao,
            "cuidado_ao_agir": alerta,
            "observacao": "É uma concentração de casos, não a prova da causa deste pedido.",
        },
        f"{causa.titulo}: {casos} dos {len(universo)} casos deste tipo",
    )


def avaliar_opcoes(excecao: Excecao, operacao: Operacao) -> Resultado:
    r = excecao.risco
    opcoes = sorted(excecao.opcoes, key=lambda opcao: opcao.acao)
    return Resultado(
        {
            "perda_esperada_sem_tratar": reais(r.total),
            "opcoes": [
                {
                    "decisao": o.acao,
                    "efeito": EFEITO_DA_ACAO[o.acao],
                    "orientacao_da_mensagem": orientar_mensagem(excecao.pedido, o.acao),
                    "custo": reais(o.custo),
                    "valor_recuperavel": reais(o.valor_recuperavel),
                    "requer_aprovacao": o.acao in REQUER_APROVACAO,
                }
                for o in opcoes
            ],
            "como_ler": (
                "valor_recuperavel é uma média esperada e já desconta o custo: não compare um com o outro. A conta não considera status, "
                "dias em aberto, outras exceções do cliente, causa nem a chance de repetir o erro."
            ),
        },
        f"{_vezes(len(opcoes), 'ação possível', 'ações possíveis')}, com perda esperada de {reais(r.total)} sem tratar",
    )


CONSULTAS: dict[str, tuple[str, Callable[[Excecao, Operacao], Resultado]]] = {
    "consultar_pedido": ("datas, status, dias em aberto, produto, entrega e origem do pedido", consultar_pedido),
    "consultar_cliente": ("histórico do cliente e outras exceções abertas dele", consultar_cliente),
    "consultar_transportadora": ("prazo, frete, problemas na rota e alternativas no estado", consultar_transportadora),
    "buscar_casos_parecidos": ("quantos casos iguais existem e onde se repetem", buscar_casos_parecidos),
    "investigar_causa": ("causa provável e cuidado para não repetir o erro", investigar_causa),
    "avaliar_opcoes": ("ações possíveis, com custo, valor e necessidade de aprovação", avaliar_opcoes),
}


def encontrar(operacao: Operacao, order_id: str) -> Excecao | None:
    return next((e for e in operacao.excecoes if e.pedido.order_id == order_id), None)
