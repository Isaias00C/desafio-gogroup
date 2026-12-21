"""O texto do relatório das análises, para conferir à mão. Cita pedidos: fica em `dados/`."""

from collections import Counter
from collections.abc import Sequence

from services.fila import Excecao
from services.premissas import PRECOS_POR_MILHAO
from utils import rotulos
from utils.formato import reais

MODELO_DE_COMPARACAO = "claude-haiku-5-5"


def _contagem(valores) -> str:
    return ", ".join(f"{nome}: {n}" for nome, n in Counter(valores).most_common()) or "nenhum"


def _fracao(acertos: list[bool]) -> str:
    return f"{sum(acertos)} de {len(acertos)} ({sum(acertos) / len(acertos):.0%})" if acertos else "sem casos"


def resumir(fechadas: Sequence[tuple[Excecao, dict]], falhas: int) -> list[str]:
    registros = [g for _, g in fechadas]
    decididos = [(e, g) for e, g in fechadas if g["acao"]]
    entrada = sum(g["tokens"]["entrada"] for g in registros)
    saida = sum(g["tokens"]["saida"] for g in registros)
    preco_entrada, preco_saida = PRECOS_POR_MILHAO[MODELO_DE_COMPARACAO]
    return [
        f"- Analisados: {len(registros)}. Sem análise porque o lote parou neles: {falhas}.",
        f"- Resultado: {_contagem(g['resultado'] for g in registros)}.",
        f"- Barrados por: {_contagem(g['barrado_por'] for g in registros if g['barrado_por'])}.",
        f"- Travas (um caso pode ter várias): {_contagem(t['codigo'] for g in registros for t in g['travas'])}.",
        f"- Como sai o que passou: {_contagem(g['como'] for g in registros if g['como'])}.",
        "- IA igual à regra, com uma opção só (não mede nada): "
        f"{_fracao([g['concorda_com_regra'] for e, g in decididos if len(e.opcoes) == 1])}.",
        "- IA igual à regra, com duas ou mais opções: "
        f"{_fracao([g['concorda_com_regra'] for e, g in decididos if len(e.opcoes) > 1])}.",
        f"- Trocas em relação à regra: {_contagem(g['acao_regra'] + ' -> ' + g['acao'] for _, g in decididos if not g['concorda_com_regra'])}.",
        f"- A IA passou para uma pessoa: {_fracao([bool(g.get('passar_para_pessoa')) for _, g in decididos])}.",
        "- A IA consultou dados antes de decidir, com duas ou mais opções: "
        f"{_fracao([bool(g.get('consultas')) for e, g in fechadas if len(e.opcoes) > 1])}. "
        f"Consultas: {_contagem(c['consulta'] for g in registros for c in g.get('consultas') or [])}.",
        f"- Esforço: {_contagem(g['complexidade'] for g in registros if g.get('complexidade'))}.",
        f"- Confiança: {_contagem(g['confianca'] for g in registros if g['confianca'])}.",
        f"- Casos com alguma resposta recusada pela conferência: {sum(bool(g['recusas']) for g in registros)}.",
        f"- Provedor e modelo: {_contagem(g['provedor'] + ' ' + g['modelo'] for g in registros)}.",
        f"- Tokens: {entrada} de entrada e {saida} de saída"
        + (f", média de {(entrada + saida) // len(registros)} por caso." if registros else "."),
        f"- Gasto estimado na Anthropic: US$ {sum(g['custo_usd'] for g in registros):.4f}. O Groq grátis custa zero. "
        f"Os mesmos tokens no {MODELO_DE_COMPARACAO}: US$ "
        f"{(entrada * preco_entrada + saida * preco_saida) / 1_000_000:.4f} (cada modelo conta tokens de um jeito).",
    ]


def _detalhe(e: Excecao, g: dict) -> list[str]:
    p = e.pedido
    travas = "; ".join(
        t["codigo"] + (f" ({t['valor']:g} / limite {t['limite']:g})" if t["limite"] is not None else "")
        for t in g["travas"]
    )
    mensagem = g["mensagem"]
    linhas = [
        f"### {p.order_id}: {rotulos.TIPOS[p.tipo]}, {rotulos.STATUS[p.status].lower()}",
        "",
        f"- Valor pago {reais(p.valor)}; em risco {reais(e.risco.total)}; dias úteis de atraso {p.dias_atraso}; "
        f"{'entregue' if p.entregue else 'não entregue'}.",
        "- Opções: "
        + "; ".join(f"{o.acao} (custa {reais(o.custo)}, recupera {reais(o.valor_recuperavel)})" for o in e.opcoes)
        + ".",
        f"- Regra: {g['acao_regra']}. IA: {g['acao'] or 'resposta reprovada'}, confiança {g['confianca'] or '-'}, "
        f"alarme falso {'-' if g['alarme_falso'] is None else 'sim' if g['alarme_falso'] else 'não'}.",
        f"- Resultado: {g['resultado']}" + (f" por {g['barrado_por']}" if g["barrado_por"] else f" ({g['como']})")
        + (f". Travas: {travas}." if travas else "."),
        f"- Esforço: {g.get('complexidade') or '-'}" + (f" ({g['motivo_da_complexidade']})" if g.get("motivo_da_complexidade") else "") + ".",
        f"- {g['provedor']} {g['modelo']}:{g['tokens']['entrada']} + {g['tokens']['saida']} tokens.",
    ]
    if g.get("consultas"):
        linhas.append("- Consultou: " + "; ".join(c["resumo"] for c in g["consultas"]) + ".")
    if g.get("motivo_para_pessoa"):
        linhas.append(f"- **Passou para uma pessoa:** {g['motivo_para_pessoa']}")
    if g["diagnostico"]:
        linhas += [f"- Diagnóstico: {g['diagnostico']}", f"- Justificativa: {g['justificativa']}"]
    if mensagem:
        texto = mensagem["texto"].replace("\n", "\n  > ")
        linhas += [f"- Mensagem para {mensagem['destinatario']}: {mensagem['assunto']}", "", f"  > {texto}"]
    if g["recusas"]:
        linhas += [f"- Recusado pela conferência: {recusa}" for recusa in g["recusas"]]
    if g["rascunho"]:
        linhas.append(f"- Rascunho recusado: {g['rascunho']}")
    linhas += ["- Conferência manual: [ ] ação certa  [ ] texto certo  Observação:", ""]
    return linhas


def montar(fechadas: Sequence[tuple[Excecao, dict]], falhas: int) -> str:
    linhas = [
        "# Análises da IA, para conferência manual",
        "",
        "Nenhum e-mail saiu: o envio é simulado. \"executado\" quer dizer que passou nas travas.",
        "",
        "## Resumo",
        "",
        *resumir(fechadas, falhas),
        "",
        "## Casos, na ordem da fila",
        "",
    ]
    for e, g in fechadas:
        linhas += _detalhe(e, g)
    return "\n".join(linhas)
