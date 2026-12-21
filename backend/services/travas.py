"""As travas da análise da IA: depois da decisão, o código diz o que vai para um operador.

Os limites vêm da tabela "Limites" de `agente/docs/regras-do-agente.md`. Com o arquivo inválido, nada sai
sozinho. Nenhuma trava depende de o modelo conhecer ou respeitar um limite.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from services.casos import VAI_PARA_PESSOA
from services.decisao import REQUER_APROVACAO
from services.envio_automatico import classificar
from services.fila import Excecao
from services.liberacao import MOTIVOS
from services.premissas import STATUS_DE_ESPERA
from services.regras import Regras
from services.risco import TIPOS_DE_ATRASO

DA_IA = frozenset({"ia_passou", "confianca_baixa"})  # quem barrou foi ela, não um limite
REENVIOS = frozenset({"reenviar", "refazer_personalizacao"})

ROTULOS_DAS_TRAVAS = {
    **{
        codigo: MOTIVOS[codigo]
        for codigo in (
            "regras_indisponiveis", "em_analise", "lote_bloqueado", "so_atraso",
            "custa_mais", "segundo_reenvio", "atraso_longo_sem_valor",
        )
    },
    "resposta_reprovada": "A resposta da IA não passou na conferência do código, mesmo com uma segunda chance.",
    "confianca_baixa": "A IA não tem segurança na decisão.",
    "ia_passou": "O agente analisou e preferiu passar o caso para uma pessoa.",
    "ja_enviado": "O agente já mandou outra ação deste pedido; uma nova depende de uma pessoa.",
    "mencao_juridica": "O caso cita Procon, Reclame Aqui ou advogado.",
    "risco_alto": "O valor em risco passa do limite para sair sem uma pessoa.",
    "reembolso_acima_do_limite": "O reembolso passa do limite para sair sem uma pessoa.",
    "acima_do_limite": "O reenvio ou a refação custa mais do que o limite para sair sozinho.",
    "teto_do_dia": "O teto de gasto automático do dia não comporta esta ação.",
    "texto_reprovado": "Texto reprovado: o que a IA escreveu não passa na conferência atual do código.",
}


@dataclass(frozen=True)
class Trava:
    codigo: str
    valor: float | None = None  # o que foi medido no caso
    limite: float | None = None

    @property
    def rotulo(self) -> str:
        return ROTULOS_DAS_TRAVAS[self.codigo]


def aplicar(
    excecao: Excecao,
    acao: str | None,
    confianca: str | None,
    textos: Sequence[str],
    regras: Regras,
    ja_reenviado: bool,
    gasto_do_dia: float,
    ia_passou: bool = False,
) -> list[Trava]:
    """Todas as travas que pegam o caso. `acao` nula é a resposta reprovada; lista vazia, sai sozinho.

    `textos` é o que se sabe do caso em texto livre: o que a IA escreveu e, quando houver, o que
    o cliente mandou.
    """
    travas = []
    if acao is None:
        travas.append(Trava("resposta_reprovada"))
    if ia_passou:
        travas.append(Trava("ia_passou"))
    if confianca == "baixa":
        travas.append(Trava("confianca_baixa"))
    if any(VAI_PARA_PESSOA.search(texto) for texto in textos):
        travas.append(Trava("mencao_juridica"))
    if regras.problema:
        return [*travas, Trava("regras_indisponiveis")]
    if excecao.risco.total > regras.limite_valor_em_risco:
        travas.append(Trava("risco_alto", excecao.risco.total, regras.limite_valor_em_risco))
    if acao in REQUER_APROVACAO:
        travas += _do_gasto(excecao, acao, regras, ja_reenviado)
        custo = _opcao(excecao, acao).custo
        # O teto só conta o que de fato sairia sozinho.
        if not travas and round(gasto_do_dia + custo, 2) > regras.teto_por_dia:
            travas.append(Trava("teto_do_dia", round(gasto_do_dia + custo, 2), regras.teto_por_dia))
    elif acao in STATUS_DE_ESPERA:
        recuperavel = _opcao(excecao, acao).valor_recuperavel
        if classificar(excecao.pedido, acao, recuperavel) is None:
            travas.append(Trava("atraso_longo_sem_valor", recuperavel))
    return travas


def _opcao(excecao: Excecao, acao: str):
    return next(o for o in excecao.opcoes if o.acao == acao)


def _do_gasto(excecao: Excecao, acao: str, regras: Regras, ja_reenviado: bool) -> list[Trava]:
    """As proteções do que gasta dinheiro: os limites e as regras contra abuso e erro repetido."""
    p, opcao = excecao.pedido, _opcao(excecao, acao)
    travas = []
    if acao == "reembolsar" and opcao.custo > regras.limite_reembolso:
        travas.append(Trava("reembolso_acima_do_limite", opcao.custo, regras.limite_reembolso))
    if acao in REENVIOS:
        if opcao.custo > regras.limite_por_acao:
            travas.append(Trava("acima_do_limite", opcao.custo, regras.limite_por_acao))
        if p.tipo == "vazamento_produto" and (p.sku, p.lote) in regras.lotes_bloqueados:
            travas.append(Trava("lote_bloqueado"))
        if p.tipo in TIPOS_DE_ATRASO:
            travas.append(Trava("so_atraso"))
        if ja_reenviado:
            travas.append(Trava("segundo_reenvio"))
    if p.status == "em_analise":
        travas.append(Trava("em_analise"))
    if opcao.valor_recuperavel <= 0:
        travas.append(Trava("custa_mais", opcao.valor_recuperavel, 0))
    return travas
