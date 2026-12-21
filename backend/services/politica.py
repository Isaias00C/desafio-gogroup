"""A política da operação: a IA escreve uma diretriz por grupo de casos e o código a aplica pedido a pedido.

Um grupo é o tipo de problema, a situação da entrega e a causa que a própria IA descobriu (`agente.padroes`).
A diretriz diz a ação, os cuidados para o problema não se repetir, até que valor reembolsar, quem executa e o
texto do e-mail. As travas de dinheiro vêm depois, em `services.travas`. Não há plano B: sem diretriz, o caso
aguarda, e a regra de `services.decisao` serve só de comparação (ver `services.placar`).
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from agente import executor
from agente.validacao import problemas_do_texto
from services import padroes
from services.esforco import NIVEIS
from services.fila import Excecao
from services.pedidos import Pedido, Rotas
from services.premissas import PADRAO
from services.risco import trocar_custo, valor_afetado
from services import premissas as fixas
from utils import rotulos

REENVIOS = frozenset({"reenviar", "refazer_personalizacao"})
QUEM = ("agente", "pessoa")
DESTINATARIO = {**executor.DESTINATARIO, "reembolsar": "cliente"}
MAXIMO_DE_CUIDADOS = 2
TAMANHO_DO_MOTIVO = 300
TOLERANCIA = 0.05  # parte do grupo em que o texto pode não servir; esses casos vão para uma pessoa
SEM_CAUSA = "sem_causa"
ORIGEM = "politica"  # marca, em cada decisão, que ela veio daqui e não de uma análise individual
SITUACOES = {
    "no_prazo": "no prazo, ainda não entregue", "atrasado": "atrasado, sem entrega",
    "atraso_longo": "atraso longo, acima da última faixa da tabela, sem entrega",
    "entregue": "já entregue", "alarme_falso": "aberto como atraso, mas sem atraso real",
}


@dataclass(frozen=True)
class Cuidado:
    rotulo: str
    o_que_e: str
    acoes: frozenset[str]
    dimensoes: frozenset[str]  # a parte da operação que ele troca ou confere
    precisa_dizer: re.Pattern  # sem isto no e-mail, o cuidado não chega a quem executa


CUIDADOS = {
    "outra_transportadora": Cuidado(
        "Enviar por outra transportadora",
        "manda por outra transportadora que atende o estado; o frete passa a ser o dela",
        REENVIOS, frozenset({"transportadora", "regiao", "uf"}), re.compile(r"\{substituta\}"),
    ),
    "outra_impressora": Cuidado(
        "Produzir em outra impressora", "produz de novo numa impressora diferente da que fez a peça",
        frozenset({"refazer_personalizacao"}), frozenset({"maquina"}), re.compile(r"impressora", re.IGNORECASE),
    ),
    "outro_lote": Cuidado(
        "Separar de outro lote", "separa a unidade nova de um lote diferente; depende de haver estoque",
        frozenset({"reenviar"}), frozenset({"lote", "sku"}), re.compile(r"\blote\b", re.IGNORECASE),
    ),
    "conferir_itens": Cuidado(
        "Conferir os itens antes de fechar a caixa", "alguém confere item a item, e o brinde, antes de lacrar",
        REENVIOS, frozenset({"cd", "turno"}), re.compile(r"\bconf[ei]r", re.IGNORECASE),
    ),
}
# O que o texto do e-mail pode trazer do pedido: o código preenche antes de conferir.
LACUNAS = ("pedido", "marca", "produto", "sku", "lote", "quantidade", "cd", "impressora", "transportadora", "substituta")
_LACUNA = re.compile(r"\{(\w+)\}")
_SAUDA_A_PROPRIA_EQUIPE = re.compile(r"\A\W*(?:ol[aá]\W+)?equipe de opera", re.IGNORECASE)


# Grupos

def situacao(p: Pedido) -> str:
    if p.alarme_falso:
        return "alarme_falso"
    if p.entregue:
        return "entregue"
    if p.dias_atraso == 0:
        return "no_prazo"
    return "atraso_longo" if p.dias_atraso > fixas.CANCELAMENTO_POR_ATRASO[-1][0] else "atrasado"


def codigo_da_causa(causa: Mapping) -> str:
    return ",".join(f"{d}={v}" for d, v in sorted(causa["filtros"].items()))


def causa_do_pedido(p: Pedido, causas: Sequence[Mapping]) -> Mapping | None:
    """A causa que a IA descobriu e que pega este pedido."""
    if p.alarme_falso:
        return None
    return next(
        (c for c in causas if c["tipo"] == p.tipo and all(padroes.valor(p, d) == v for d, v in c["filtros"].items())),
        None,
    )


def grupo_do_pedido(p: Pedido, causas: Sequence[Mapping]) -> str:
    causa = causa_do_pedido(p, causas)
    return f"{p.tipo}|{situacao(p)}|{codigo_da_causa(causa) if causa else SEM_CAUSA}"


def agrupar(fila: Sequence[Excecao], causas: Sequence[Mapping]) -> dict[str, list[Excecao]]:
    grupos: dict[str, list[Excecao]] = {}
    for e in fila:
        grupos.setdefault(grupo_do_pedido(e.pedido, causas), []).append(e)
    return dict(sorted(grupos.items()))


def rotulo_do_grupo(codigo: str) -> str:
    tipo, situacao_, causa = codigo.split("|", 2)
    partes = [rotulos.TIPOS[tipo], SITUACOES[situacao_].replace(", acima da última faixa da tabela", "")]
    if causa != SEM_CAUSA:
        filtros = [item.split("=", 1) for item in causa.split(",")]
        partes.append(" e ".join(f"{padroes.DIMENSOES[d]}: {v}" for d, v in filtros))
    return ", ".join(partes)


# Aplicação a um pedido

def substitutas(rotas: Rotas, causas: Sequence[Mapping]) -> dict[str, list]:
    """Por `transportadora|uf`, a alternativa de menor frete. Evita as que a IA apontou como causa, se der."""
    apontadas = {c["filtros"]["transportadora"] for c in causas if "transportadora" in c["filtros"]}
    escolhidas = {}
    for atual, uf in rotas:
        outras = [(nome in apontadas, r.frete, nome) for (nome, estado), r in rotas.items() if estado == uf and nome != atual]
        if outras:
            _, frete, nome = min(outras)
            escolhidas[f"{atual}|{uf}"] = [nome, frete]
    return escolhidas


def _substituta(p: Pedido, politica: Mapping) -> list | None:
    return politica["substitutas"].get(f"{p.transportadora}|{p.uf}")


def acao_no_pedido(e: Excecao, diretriz: Mapping) -> str:
    """A ação do grupo, ou o reembolso quando ele custa até o valor que a IA fixou."""
    reembolso = next((o for o in e.opcoes if o.acao == "reembolsar"), None)
    if reembolso and reembolso.custo <= diretriz["reembolsar_ate"]:
        return "reembolsar"
    return diretriz["acao"]


def cuidados_no_pedido(e: Excecao, acao: str, diretriz: Mapping, politica: Mapping) -> tuple[str, ...]:
    """Só os que valem para a ação e que dá para cumprir neste pedido."""
    return tuple(
        c for c in diretriz["cuidados"]
        if acao in CUIDADOS[c].acoes and (c != "outra_transportadora" or _substituta(e.pedido, politica))
    )


def custo_com_cuidados(e: Excecao, acao: str, cuidados: Sequence[str], politica: Mapping) -> float:
    custo = next(o.custo for o in e.opcoes if o.acao == acao)
    if "outra_transportadora" not in cuidados:
        return custo
    return round(valor_afetado(e.pedido) * fixas.CMV + _substituta(e.pedido, politica)[1], 2)


def preparar(e: Excecao, politica: Mapping | None) -> tuple[Excecao, str, tuple[str, ...], Mapping] | None:
    """O caso com o custo já ajustado pelos cuidados, a ação, os cuidados e a diretriz. None: aguarda."""
    if politica is None:
        return None
    diretriz = politica["diretrizes"].get(grupo_do_pedido(e.pedido, politica["causas"]))
    if diretriz is None:
        return None
    acao = acao_no_pedido(e, diretriz)
    if acao not in [o.acao for o in e.opcoes]:
        return None
    cuidados = cuidados_no_pedido(e, acao, diretriz, politica)
    custo = custo_com_cuidados(e, acao, cuidados, politica)
    return com_custo(e, acao, custo), acao, cuidados, diretriz


def com_custo(e: Excecao, acao: str, custo: float) -> Excecao:
    return replace(e, opcoes=trocar_custo(e.opcoes, acao, custo, e.risco, PADRAO))


def _preencher(texto: str, p: Pedido, politica: Mapping) -> str:
    outra = _substituta(p, politica)
    valores = {
        "pedido": p.order_id, "marca": p.marca, "produto": p.produto, "sku": p.sku, "lote": p.lote,
        "quantidade": str(p.qtd_itens), "cd": p.cd, "impressora": p.maquina or "", "transportadora": p.transportadora,
        "substituta": outra[0] if outra else "",
    }
    return _LACUNA.sub(lambda m: valores.get(m[1], m[0]), texto)


def mensagem_do_pedido(p: Pedido, acao: str, diretriz: Mapping, politica: Mapping) -> dict | None:
    modelo = diretriz["mensagens"].get(acao)
    if modelo is None:
        return None
    return {
        "destinatario": DESTINATARIO[acao],
        "assunto": _preencher(modelo["assunto"], p, politica),
        "texto": _preencher(modelo["texto"], p, politica),
    }


def decisao_do_pedido(pronto: tuple, politica: Mapping) -> dict:
    """A decisão no formato das análises por pedido, para passar pelas mesmas travas e telas."""
    e, acao, cuidados, diretriz = pronto
    outra = _substituta(e.pedido, politica)
    passa = diretriz["quem"] == "pessoa"
    return {
        "origem": ORIGEM,
        "grupo": grupo_do_pedido(e.pedido, politica["causas"]),
        "acao": acao,
        "cuidados": list(cuidados),
        "alarme_falso": e.pedido.alarme_falso,
        "diagnostico": None,
        "justificativa": diretriz["motivo"],
        "confianca": diretriz["confianca"],
        "complexidade": diretriz["complexidade"],
        "motivo_da_complexidade": None,
        "passar_para_pessoa": passa,
        "motivo_para_pessoa": diretriz["motivo"] if passa else None,
        "mensagem": mensagem_do_pedido(e.pedido, acao, diretriz, politica),
        # O que o texto pode citar além dos fatos do caso.
        "consultado": f"{outra[0]}." if outra else None,
        "consultas": [],
        "acao_regra": e.decisao.acao,
        "concorda_com_regra": acao == e.decisao.acao,
        **{campo: politica.get(campo) for campo in ("provedor", "modelo", "feito_em")},
    }


# Conferência do que a IA propõe

def _texto(valor: object, maximo: int) -> bool:
    return isinstance(valor, str) and 0 < len(valor.strip()) <= maximo


def conferir_escolhas(d: object, casos: Sequence[Excecao]) -> list[str]:
    """Só a parte que muda a conta: ação, reembolso e cuidados."""
    if not isinstance(d, dict):
        return ["a diretriz precisa ser um objeto"]
    acoes = [o.acao for o in casos[0].opcoes]
    erros = []
    if d.get("acao") not in acoes:
        erros.append(f"acao precisa ser uma destas: {', '.join(acoes)}")
    ate = d.get("reembolsar_ate")
    if isinstance(ate, bool) or not isinstance(ate, (int, float)) or not 0 <= ate <= 10_000:
        erros.append("reembolsar_ate precisa ser um valor em reais; use 0 para não reembolsar os baratos")
    elif ate and "reembolsar" not in acoes:
        erros.append("reembolsar não é possível neste grupo: use reembolsar_ate 0")
    cuidados = d.get("cuidados")
    if not isinstance(cuidados, list) or len(cuidados) > MAXIMO_DE_CUIDADOS or len(set(map(str, cuidados))) != len(cuidados):
        erros.append(f"cuidados precisa ser uma lista sem repetição de até {MAXIMO_DE_CUIDADOS}")
    else:
        for c in cuidados:
            if c not in CUIDADOS:
                erros.append(f"o cuidado {c} não existe")
            elif d.get("acao") not in CUIDADOS[c].acoes:
                erros.append(f"o cuidado {c} não se aplica à ação {d.get('acao')}")
    return erros


def acoes_usadas(d: Mapping, casos: Sequence[Excecao]) -> list[str]:
    """As ações que esta diretriz põe em prática no grupo de hoje."""
    return sorted({acao_no_pedido(e, d) for e in casos})


def conferir(d: object, casos: Sequence[Excecao], politica: Mapping, fatos) -> list[str]:
    """Problemas da diretriz, em frases que servem de correção. `fatos(e)` é o texto com o que se sabe do caso.

    O e-mail é conferido depois de preenchido, em cada pedido do grupo, com as regras das análises por pedido.
    """
    erros = conferir_escolhas(d, casos)
    if erros:
        return erros
    if d.get("quem") not in QUEM:
        erros.append("quem precisa ser agente ou pessoa")
    if d.get("complexidade") not in NIVEIS:
        erros.append(f"complexidade precisa ser {', '.join(NIVEIS)}")
    if d.get("confianca") not in ("alta", "media", "baixa"):
        erros.append("confianca precisa ser alta, media ou baixa")
    if not _texto(d.get("motivo"), TAMANHO_DO_MOTIVO):
        erros.append(f"motivo precisa ser um texto de até {TAMANHO_DO_MOTIVO} caracteres")
    elif padroes.NUMERO_SOLTO.search(d["motivo"]):
        erros.append("motivo: não escreva números, o sistema mostra")
    erros += _conferir_modelos(d, casos)
    return erros or _conferir_nos_pedidos(d, casos, politica, fatos)


def _conferir_modelos(d: Mapping, casos: Sequence[Excecao]) -> list[str]:
    mensagens, erros = d.get("mensagens"), []
    if not isinstance(mensagens, dict):
        return ["mensagens precisa trazer o e-mail de cada ação usada"]
    for acao in acoes_usadas(d, casos):
        if acao not in DESTINATARIO:
            continue
        m = mensagens.get(acao)
        if not isinstance(m, dict) or not _texto(m.get("assunto"), 150) or not _texto(m.get("texto"), 1800):
            erros.append(f"falta o e-mail da ação {acao}, com assunto e texto")
            continue
        texto = f"{m['assunto']}\n{m['texto']}"
        estranhas = sorted(set(_LACUNA.findall(texto)) - set(LACUNAS))
        if estranhas:
            erros.append(f"e-mail de {acao}: as lacunas {', '.join(estranhas)} não existem")
        if DESTINATARIO[acao] != "cd" and _SAUDA_A_PROPRIA_EQUIPE.search(m["texto"]):
            erros.append(f"e-mail de {acao}: Equipe de Operações é quem assina, não quem recebe; comece só com 'Olá'")
        for c in d["cuidados"]:
            if acao in CUIDADOS[c].acoes and not CUIDADOS[c].precisa_dizer.search(texto):
                falta = "{substituta}, a transportadora nova" if c == "outra_transportadora" else c.replace("_", " ")
                erros.append(f"e-mail de {acao}: quem executa precisa ler o cuidado: cite {falta}")
    return erros


def _conferir_nos_pedidos(d: Mapping, casos: Sequence[Excecao], politica: Mapping, fatos) -> list[str]:
    grupo = grupo_do_pedido(casos[0].pedido, politica["causas"])
    provisoria = {**politica, "diretrizes": {grupo: d}}
    ruins, exemplo = 0, None
    for e in casos:
        pronto = preparar(e, provisoria)
        decisao = decisao_do_pedido(pronto, provisoria)
        conhecido = f"{fatos(e)}\n{decisao['consultado'] or ''}"
        achados = problemas_do_texto(decisao, e.pedido, conhecido, DESTINATARIO)
        if achados:
            ruins += 1
            exemplo = exemplo or "; ".join(f"{campo}: {', '.join(erros)}" for campo, erros in achados.items())
    if ruins <= TOLERANCIA * len(casos):
        return []
    return [f"o texto não serve em {ruins} dos {len(casos)} casos do grupo; no primeiro: {exemplo}"]
