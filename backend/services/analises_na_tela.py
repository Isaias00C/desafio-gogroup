"""A análise da IA já gravada, no formato das telas, e a fila que sai dela. Só leitura.

Só aparece a análise que ainda vale para o caso, com as travas e a conferência de texto de agora.
O campo que a conferência recusa não sai. Sem o arquivo, não há o que mostrar.
"""

import re
from collections import Counter
from collections.abc import Mapping, Sequence

from agente import executor
from agente.validacao import DINHEIRO
from repositories.execucoes_json import ArquivoDeExecucoes
from services import fila_da_ia
from services.analises import Analises, hoje_em_brasilia, montar_contexto
from services.decisao import ROTULOS
from services.fila import Excecao
from services.premissas import PRECOS_POR_MILHAO
from services.regras import Regras

SEM_ANALISES: dict[str, dict] = {}
SITUACOES = {"executado": "passou", "barrado": "precisa_de_voce"}
# As listas não levam valor em reais nem dado do cliente: a frase da IA que citar um deles não sai.
_DADO_RESERVADO = re.compile(
    r"R\$|\breais\b|alto valor|receita|ticket|recompra|exce[cç](?:ão|ões)|contatos? com o atendimento|hist[oó]rico|"
    r"cliente[^.;]*\b\d+\s+(?:pedidos|compras|contatos)",
    re.IGNORECASE,
)


def _vista(excecao: Excecao, final: dict) -> dict:
    reprovados = final.get("campos_reprovados") or []
    mostrar = lambda campo: None if campo in reprovados else final.get(campo)
    acao, mensagem, envio = final.get("acao"), mostrar("mensagem"), final.get("envio")
    return {
        "order_id": excecao.pedido.order_id,
        "situacao": SITUACOES[final["resultado"]],
        "como": final.get("como"),
        "acao": acao,
        "acao_rotulo": ROTULOS[acao] if acao else None,
        "acao_regra_rotulo": ROTULOS[excecao.decisao.acao],
        "concorda_com_regra": acao == excecao.decisao.acao if acao else None,
        "diagnostico": mostrar("diagnostico"),
        "justificativa": mostrar("justificativa"),
        "confianca": final.get("confianca"),
        "travas": [{c: t[c] for c in ("codigo", "rotulo", "valor", "limite")} for t in final["travas"]],
        "mensagem": {c: mensagem[c] for c in ("destinatario", "assunto", "texto")} if mensagem else None,
        "provedor": final.get("provedor"),
        "modelo": final.get("modelo"),
        "feito_em": final.get("feito_em"),
        "envio": {"modo": envio["modo"], "em": envio["registrado_em"]} if envio else None,
    }


class AnalisesNaTela:
    """As análises vigentes, por número do pedido e na ordem da fila. Recalcula só quando algo muda."""

    def __init__(self) -> None:
        self._analises = Analises()
        self._execucoes = ArquivoDeExecucoes(executor.VERSAO)
        self._ultima: tuple | None = None  # (o que foi lido, o resultado)
        self._fila: tuple | None = None  # (análises, fila da regra, regras, a fila que sai delas)

    def custo_por_caso(self) -> float | None:
        """Em US$, a média dos tokens já gastos ao preço do Haiku, mesmo no que saiu de graça pelo Groq."""
        usados = [g["tokens"] for g in self._analises.guardadas().values() if g.get("tokens")]
        if not usados:
            return None
        entrada, saida = PRECOS_POR_MILHAO["claude-haiku-5-5"]
        return sum(t["entrada"] * entrada + t["saida"] * saida for t in usados) / len(usados) / 1_000_000

    def aplicar(self, fila: tuple[Excecao, ...], regras: Regras) -> tuple[Excecao, ...]:
        """A fila com as decisões da IA: a mesma tupla enquanto nada muda."""
        vistas, feita = self.ler(fila, regras), self._fila
        if feita and feita[0] is vistas and feita[1:3] == (fila, regras):
            return feita[3]
        nova = fila_da_ia.aplicar(fila, vistas, regras)
        self._fila = (vistas, fila, regras, nova)
        return nova

    def ler(self, fila: tuple[Excecao, ...], regras: Regras) -> dict[str, dict]:
        guardadas = self._analises.guardadas()
        if not guardadas:
            return SEM_ANALISES
        contexto = montar_contexto(fila, regras, self._execucoes)
        lido = (guardadas, contexto.ja_reenviados, hoje_em_brasilia(), regras, fila)  # o teto é por dia
        ultima = self._ultima
        if ultima and ultima[0][0] is guardadas and ultima[0][1:] == lido[1:]:
            return ultima[1]
        finais = {e.pedido.order_id: _vista(e, final) for e, final in self._analises.avaliar(fila, contexto)}
        vistas = {e.pedido.order_id: finais[e.pedido.order_id] for e in fila if e.pedido.order_id in finais}
        self._ultima = (lido, vistas)
        return vistas


def execucoes(vistas: Mapping[str, dict]) -> dict[str, dict]:
    """O e-mail (simulado) que a IA já mandou, por número do pedido."""
    feitas = {}
    for order_id, vista in vistas.items():
        envio, mensagem = vista["envio"], _mensagem_da_lista(vista["mensagem"])
        if envio and mensagem and vista["situacao"] == "passou":
            feitas[order_id] = {
                "resultado": "enviado", "feito_em": envio["em"], "envio": envio["modo"], **mensagem, "motivo": None,
            }
    return feitas


def _sem_valores(travas: Sequence[dict]) -> list[dict]:
    return [{"codigo": t["codigo"], "rotulo": t["rotulo"]} for t in travas]


def no_item(vista: dict | None) -> dict | None:
    """O que vai em cada item de lista."""
    if vista is None:
        return None
    return {**{c: vista[c] for c in ("situacao", "confianca", "feito_em", "concorda_com_regra")}, "travas": _sem_valores(vista["travas"])}


def no_detalhe(vista: dict | None) -> dict | None:
    if vista is None:
        return None
    return {c: valor for c, valor in vista.items() if c not in ("order_id", "como")}


def _reservado(texto: str | None) -> str | None:
    """Tira as frases com dado que a lista não leva. Sem frase nenhuma, None."""
    if not texto:
        return None
    frases = re.split(r"(?<=[.!?;])\s+", texto)
    return " ".join(f for f in frases if not _DADO_RESERVADO.search(f) and not DINHEIRO.search(f)) or None


def _mensagem_da_lista(mensagem: dict | None) -> dict | None:
    """Um e-mail não se corta: com dado reservado, não sai na lista."""
    if not mensagem:
        return None
    texto = f"{mensagem['assunto']}\n{mensagem['texto']}"
    return None if _DADO_RESERVADO.search(texto) or DINHEIRO.search(texto) else mensagem


def _linha(vista: dict) -> dict:
    campos = ("order_id", "acao", "acao_rotulo", "situacao", "como", "confianca", "feito_em", "envio")
    return {
        **{c: vista[c] for c in campos},
        "travas": _sem_valores(vista["travas"]),
        "justificativa": _reservado(vista["justificativa"]),
        "mensagem": _mensagem_da_lista(vista["mensagem"]),
    }


def listar(
    vistas: Mapping[str, dict],
    situacao: str | None = None,
    trava: str | None = None,
    pagina: int = 1,
    por_pagina: int = 50,
    ultima_rodada: dict | None = None,
) -> dict:
    """`contagem` e `travas` são do conjunto inteiro; `total` e `itens`, do que os filtros pegam."""
    todas = list(vistas.values())
    achadas = [
        v for v in todas
        if (situacao is None or v["situacao"] == situacao)
        and (trava is None or any(t["codigo"] == trava for t in v["travas"]))
    ]
    por_situacao = Counter(v["situacao"] for v in todas)
    rotulos = {t["codigo"]: t["rotulo"] for v in todas for t in v["travas"]}
    casos = Counter(codigo for v in todas for codigo in {t["codigo"] for t in v["travas"]})
    inicio = (pagina - 1) * por_pagina
    return {
        "total": len(achadas),
        "pagina": pagina,
        "por_pagina": por_pagina,
        "contagem": {
            "analisados": len(todas),
            "passou": por_situacao["passou"],
            "precisa_de_voce": por_situacao["precisa_de_voce"],
        },
        "travas": [{"codigo": c, "rotulo": rotulos[c], "casos": n} for c, n in casos.most_common()],
        "itens": [_linha(v) for v in achadas[inicio : inicio + por_pagina]],
        "ultima_rodada": ultima_rodada,
    }
