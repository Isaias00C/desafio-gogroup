"""A análise da IA já gravada, no formato das telas, e a fila que sai dela. Só leitura.

Só aparece a análise que ainda vale para o caso, com as travas e a conferência de texto de agora.
O campo que a conferência recusa não sai. Sem o arquivo, não há o que mostrar.
"""

import re
from collections import Counter
from collections.abc import Mapping, Sequence

from agente import executor
from agente.plano import VERSAO as VERSAO_DO_PLANO
from agente.politica import VERSAO as VERSAO_DA_POLITICA
from agente.validacao import DINHEIRO
from repositories.execucoes_json import ArquivoDeExecucoes
from repositories.plano_json import ArquivoDoPlano
from repositories.politica_json import ArquivoDaPolitica
from services import fila_da_ia, limites, politica
from services.analises import Analises, montar_contexto
from services.decisao import rotulo_da_acao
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
        "acao_rotulo": rotulo_da_acao(acao, excecao.pedido.tipo) if acao else None,
        "origem": politica.ORIGEM if final.get("origem") == politica.ORIGEM else "individual",
        "cuidados": [politica.CUIDADOS[c].rotulo for c in final.get("cuidados") or []],
        "outra_impressora": "outra_impressora" in (final.get("cuidados") or []),
        "custo_acao": final.get("custo_acao"),
        "acao_regra_rotulo": rotulo_da_acao(excecao.decisao.acao, excecao.pedido.tipo),
        "concorda_com_regra": acao == excecao.decisao.acao if acao else None,
        "diagnostico": mostrar("diagnostico"),
        "justificativa": mostrar("justificativa"),
        "confianca": final.get("confianca"),
        "complexidade": final.get("complexidade"),
        "complexidade_motivo": final.get("motivo_da_complexidade"),
        "motivo_para_pessoa": mostrar("motivo_para_pessoa"),
        "consultas": [c["resumo"] for c in final.get("consultas") or []],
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
        self._plano = ArquivoDoPlano(VERSAO_DO_PLANO)
        self._politica = ArquivoDaPolitica(VERSAO_DA_POLITICA)
        self._ultima: tuple | None = None  # (o que foi lido, o resultado)
        self._limites: tuple | None = None  # (a fila do site, a comparação)
        self._fila: tuple | None = None  # (análises, fila da regra, regras, plano, a fila que sai deles)

    def custo_por_caso(self) -> float | None:
        """Em US$, o que a IA gastou por caso decidido, ao preço do Haiku, mesmo no que saiu de graça pelo Groq."""
        guardadas, da_politica = self._analises.guardadas(), self.politica()
        usados = [g["tokens"] for g in guardadas.values() if g.get("tokens")]
        decididos = len(usados)
        if da_politica:
            usados.append(da_politica["tokens"])
            decididos = max(decididos, len(self._ultima[1]) if self._ultima else 0)
        if not usados or not decididos:
            return None
        entrada, saida = PRECOS_POR_MILHAO["claude-haiku-5-5"]
        return sum(t["entrada"] * entrada + t["saida"] * saida for t in usados) / decididos / 1_000_000

    def politica(self) -> dict | None:
        """A última política que a IA escreveu: decide os casos sem análise individual."""
        return self._politica.ultima()

    def plano(self) -> dict | None:
        """O último plano do dia que a IA montou. Se ele ainda vale, quem diz é a fila."""
        return self._plano.ultimo()

    def aplicar(self, fila: tuple[Excecao, ...], regras: Regras) -> tuple[Excecao, ...]:
        """A fila com as decisões da IA: a mesma tupla enquanto nada muda."""
        vistas, plano, feita = self.ler(fila, regras), self.plano(), self._fila
        if feita and feita[0] is vistas and feita[1:4] == (fila, regras, plano):
            return feita[4]
        nova = fila_da_ia.aplicar(fila, vistas, regras, plano)
        self._fila = (vistas, fila, regras, plano, nova)
        return nova

    def simular(self, fila: tuple[Excecao, ...], regras: Regras) -> tuple[Excecao, ...]:
        """A fila com outros limites e as mesmas decisões da IA, como se nada tivesse saído ainda."""
        contexto = montar_contexto(fila, regras, self._execucoes, politica=self.politica())
        finais = self._analises.avaliar(fila, contexto, do_zero=True)
        return fila_da_ia.aplicar(fila, {e.pedido.order_id: _vista(e, f) for e, f in finais}, regras, self.plano())

    def comparar_limites(self, fila: tuple[Excecao, ...], regras: Regras) -> dict:
        """A resposta de GET /api/limites. Refaz a conta só quando a fila do site muda."""
        do_site = self.aplicar(fila, regras)
        if self._limites is None or self._limites[0] is not do_site:
            self._limites = (do_site, limites.comparar(do_site, regras, lambda outras: self.simular(fila, outras)))
        return self._limites[1]

    def ler(self, fila: tuple[Excecao, ...], regras: Regras) -> dict[str, dict]:
        guardadas, da_politica = self._analises.guardadas(), self.politica()
        if not guardadas and not da_politica:
            return SEM_ANALISES
        contexto = montar_contexto(fila, regras, self._execucoes, politica=da_politica)
        lido = (guardadas, da_politica, contexto.ja_reenviados, regras, fila)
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
    return {**{c: vista[c] for c in ("situacao", "origem", "confianca", "feito_em", "concorda_com_regra")}, "travas": _sem_valores(vista["travas"])}


def no_detalhe(vista: dict | None) -> dict | None:
    if vista is None:
        return None
    return {c: valor for c, valor in vista.items() if c not in ("order_id", "como", "custo_acao", "outra_impressora")}


def sem_gravar(excecao: Excecao, final: dict) -> dict:
    """Uma análise que acabou de sair do modelo, no formato do caso aberto."""
    return no_detalhe(_vista(excecao, final))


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
    campos = ("order_id", "origem", "cuidados", "acao", "acao_rotulo", "situacao", "como", "confianca", "feito_em", "envio")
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
    """Da mais recente para a mais antiga. `contagem` e `travas` são do conjunto inteiro; `total` e `itens`, dos filtros."""
    todas = list(vistas.values())
    achadas = [
        v for v in todas
        if (situacao is None or v["situacao"] == situacao)
        and (trava is None or any(t["codigo"] == trava for t in v["travas"]))
    ]
    achadas.sort(key=lambda v: v["feito_em"] or "", reverse=True)  # estável: no empate, vale a ordem da fila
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
            "pela_politica": sum(v["origem"] == politica.ORIGEM for v in todas),
        },
        "travas": [{"codigo": c, "rotulo": rotulos[c], "casos": n} for c, n in casos.most_common()],
        "itens": [_linha(v) for v in achadas[inicio : inicio + por_pagina]],
        # A hora do item logo antes desta página: a tela encaixa ali o que o operador aprovou no navegador.
        "anterior_em": achadas[inicio - 1]["feito_em"] if 0 < inicio <= len(achadas) else None,
        "ultima_rodada": ultima_rodada,
    }
