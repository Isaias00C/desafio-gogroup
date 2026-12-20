"""A fila que o site mostra: a análise da IA manda na ação, na ordem e em quem faz.

Passou nas travas, a IA fez. Barrado, vai para uma pessoa com a recomendação da IA e as travas como motivo.
Sem análise, o caso fica aguardando: nada sai só pela regra. Os números continuam sendo os do cálculo.
"""

from collections.abc import Mapping, Sequence
from dataclasses import replace

from services import liberacao
from services.decisao import REQUER_APROVACAO, Decisao
from services.fila import Excecao, organizar
from services.premissas import PADRAO
from services.regras import Regras
from services.risco import contar_excecoes_por_cliente

SEM_JUSTIFICATIVA = "Ação escolhida pela IA."


def aplicar(excecoes: Sequence[Excecao], analises: Mapping[str, dict], regras: Regras) -> tuple[Excecao, ...]:
    """`analises` é por número do pedido, no formato de `services.analises_na_tela`."""
    pedidos = [e.pedido for e in excecoes]
    por_cliente, abertas = contar_excecoes_por_cliente(pedidos), liberacao.excecoes_abertas(pedidos)
    marcadas = []
    for e in excecoes:
        marcada = _marcar(_limpar(e), analises.get(e.pedido.order_id), regras)
        if marcada.acao_envio:
            cliente = e.pedido.customer_id
            reenvio, barrado = liberacao.reenvio_confirmado(
                e.pedido, por_cliente[cliente], abertas[cliente], PADRAO, regras
            )
            marcada = replace(marcada, reenvio=reenvio, impedimento_reenvio=barrado)
        marcadas.append(marcada)
    return tuple(organizar(marcadas))


def _limpar(e: Excecao) -> Excecao:
    """Tira o que a regra tinha deixado sair sozinho."""
    return replace(
        e, envio_automatico=False, vai_para_pessoa=False, acao_envio=None, liberado=False, dia_liberacao=None,
        nao_enviado=False, outra_impressora=False, reenvio=None, impedimento_reenvio="regras_indisponiveis",
        regra_pessoa=None, travas_ia=(), tratar_hoje=False, posicao=None, reserva_atraso=False,
    )


def _marcar(e: Excecao, analise: dict | None, regras: Regras) -> Excecao:
    if analise is None:
        return replace(
            e, regra_pessoa="aguardando_ia",
            outra_impressora=liberacao.outra_impressora(e.pedido, e.decisao.acao, regras),
        )
    acao = analise["acao"]
    if acao:
        e = replace(e, decisao=Decisao(acao, "ia", analise["justificativa"] or SEM_JUSTIFICATIVA))
        e = replace(e, outra_impressora=liberacao.outra_impressora(e.pedido, acao, regras))
    if analise["situacao"] != "passou":
        travas = tuple(t["codigo"] for t in analise["travas"])
        return replace(e, travas_ia=travas, regra_pessoa=travas[0])
    como = analise["como"]
    if acao in REQUER_APROVACAO:
        return replace(e, liberado=True, dia_liberacao=1)
    return replace(
        e,
        envio_automatico=como == "mensagem",
        vai_para_pessoa=como == "acompanhamento",
        nao_enviado=como == "registro",
        acao_envio=acao if como in ("mensagem", "acompanhamento") else None,
    )
