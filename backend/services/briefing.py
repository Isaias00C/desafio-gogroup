"""Briefing da gestão e do operador, montado pelo código a partir dos números calculados.

A tela mostra os números; o único texto é uma frase de destaque por perfil.
A IA pode redigir essas frases, pelo script `scripts/redigir_briefing.py`. O texto dela só
entra se os números forem os mesmos e se foi escrito sobre o texto que vale hoje; abrir a
página nunca depende do modelo.
"""

import hashlib
import json
import re
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime

from services.fila import Excecao, dependem_de_pessoa
from services.prazos import HOJE
from services.premissas import CAPACIDADE_DIA, DIAS_SIMULADOS, RESERVA_ATRASO_ACIMA_DE
from utils.formato import reais

ORIGEM_DOS_DADOS = "Arquivos do desafio: uma foto de 30/09/2026, não é tempo real"
PARTES = ("gestao", "operador")

_NUMERO = re.compile(r"(?:R\$\s*)?\d+(?:[.,]\d+)*(?:\s*%)?")
_SEM_ESPACO = str.maketrans("", "", " \u00a0\u202f")


def _milhar(numero: int) -> str:
    return f"{numero:,}".replace(",", ".")


def _plural(quantidade: int, singular: str, plural: str) -> str:
    return f"{_milhar(quantidade)} {singular if quantidade == 1 else plural}"


def montar(fila: Sequence[Excecao], resumo: dict, acompanhamento: dict, causas: dict) -> dict:
    numeros = _numeros_do_dia(fila, resumo, acompanhamento, causas)
    return {
        "gerado_em": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_referencia": HOJE.isoformat(),
        "origem_dados": ORIGEM_DOS_DADOS,
        "qualidade": _qualidade(fila),
        "autor": "regra",
        "numeros": numeros,
        "gestao": [_item("Destaque", _destaque_da_gestao(numeros))],
        "operador": [_item("Destaque", _destaque_do_operador(numeros))],
    }


def _qualidade(fila: Sequence[Excecao]) -> list[str]:
    pedidos = [e.pedido for e in fila]
    repetidas = sum(p.linhas_no_arquivo - 1 for p in pedidos)
    datas = sum(p.prometida_sistema != p.prometida_correta for p in pedidos)
    alarmes = sum(p.alarme_falso for p in pedidos)
    achados = [
        (repetidas, f"{_plural(repetidas, 'linha repetida', 'linhas repetidas')} no arquivo de pedidos; "
         "vale o status mais avançado."),
        (datas, f"{_plural(datas, 'pedido tem', 'pedidos têm')} data prometida diferente da conta em dias "
         "úteis; usamos a conta correta."),
        (alarmes, f"{_plural(alarmes, 'exceção aberta como atraso está', 'exceções abertas como atraso estão')} "
         "no prazo pela conta em dias úteis."),
    ]
    return [frase for quantidade, frase in achados if quantidade]


def _numeros_do_dia(fila: Sequence[Excecao], resumo: dict, acompanhamento: dict, causas: dict) -> dict:
    """Os três blocos da tela: o que está em risco, o que há para fazer e o que o agente já fez."""
    envio = resumo["envio_automatico"]
    pessoa = dependem_de_pessoa(fila)
    aprovar = sum(e.pede_aprovacao for e in pessoa)
    # Estados no último dia simulado, mais os encerrados por motivo.
    motivos = {m["codigo"]: m["quantidade"] for m in acompanhamento["encerrados_por_motivo"]}
    fim = {**acompanhamento["dias"][-1], **motivos}
    gargalos = causas["causas"][:3]  # na ordem do agente
    return {
        "risco": {
            "perda_esperada": resumo["valor_em_risco"],
            "atrasados_longos": sum(
                not e.pedido.entregue
                and e.pedido.tipo != "pagamento_pendente"
                and e.pedido.dias_atraso > RESERVA_ATRASO_ACIMA_DE
                for e in fila
            ),
            "atraso_acima_de": RESERVA_ATRASO_ACIMA_DE,
            "excecoes": resumo["total_excecoes"],
            "capacidade_dia": CAPACIDADE_DIA,
            "dias_de_fila": envio["dias_de_fila"],
            "gargalos": [
                {campo: c[campo] for campo in ("titulo", "casos", "total", "valor_em_risco")} for c in gargalos
            ],
        },
        "fazer": {
            "hoje": len(pessoa),
            "aprovar": aprovar,
            "assumir": len(pessoa) - aprovar,
            "atrasos_longos": sum(e.reserva_atraso for e in pessoa),
            "pelo_plano": sum(e.ordem_plano is not None for e in pessoa),
        },
        "feito": {
            "mensagens": envio["enviados"],
            "liberados": envio["liberados_hoje"],
            "gasto_liberado": envio["gasto_hoje"],
            "acompanhados": acompanhamento["total_casos"],
            "dias": DIAS_SIMULADOS,
            "resolvidos": fim["resolvido"] + fim["reenviado"],  # nos dois a entrega foi confirmada
            "com_pessoa": fim["com_pessoa"],
            "aguardando_aprovacao": fim["aguardando_aprovacao"],
        },
    }


def _destaque_da_gestao(numeros: dict) -> str:
    aprovar = numeros["fazer"]["aprovar"]
    frase = f"Hoje, {_plural(aprovar, 'ação espera', 'ações esperam')} aprovação."
    gargalos = numeros["risco"]["gargalos"]
    if gargalos:
        maior = gargalos[0]
        frase += (
            f" A principal causa apontada pelo agente é {maior['titulo']}, com {reais(maior['valor_em_risco'])} em risco."
        )
    return frase


def _destaque_do_operador(numeros: dict) -> str:
    longos = numeros["fazer"]["atrasos_longos"]
    pelo_plano = numeros["fazer"]["pelo_plano"]
    if not longos:
        ordem = "segue o plano do dia do agente" if pelo_plano else "começa pelo maior valor recuperável"
        return f"Siga a ordem da lista, que {ordem}."
    demais = "seguem o plano do dia do agente" if pelo_plano else "vêm pelo maior valor recuperável"
    return f"Siga a ordem da lista. Os primeiros {_milhar(longos)} são atrasos longos; os demais {demais}."


def _item(pergunta: str, resposta: str) -> dict[str, str]:
    return {"pergunta": pergunta, "resposta": resposta}


# Redação da IA


def assinatura(briefing: dict) -> str:
    base = [briefing[parte] for parte in PARTES]
    return hashlib.sha256(json.dumps(base, ensure_ascii=False).encode()).hexdigest()[:16]


def _numeros(texto: str) -> Counter:
    return Counter(n.translate(_SEM_ESPACO) for n in _NUMERO.findall(texto))


def conferir_redacao(briefing: dict, redigido: dict) -> list[str]:
    """Problemas do texto da IA, em frases que servem de correção. Lista vazia: pode usar."""
    erros = []
    for parte in PARTES:
        textos = redigido.get(parte)
        if not isinstance(textos, list) or len(textos) != len(briefing[parte]):
            erros.append(f"{parte} precisa ter {len(briefing[parte])} respostas, na mesma ordem")
            continue
        for numero, (base, texto) in enumerate(zip(briefing[parte], textos), start=1):
            onde = f"{parte}, resposta {numero}"
            if not isinstance(texto, str) or not 0 < len(texto) <= 700:
                erros.append(f"{onde}: precisa ser um texto de até 700 caracteres")
            elif _numeros(texto) != _numeros(base["resposta"]):
                esperados = ", ".join(sorted(_numeros(base["resposta"]).elements())) or "nenhum"
                erros.append(f"{onde}: use exatamente estes números, sem outros: {esperados}")
            elif "simulad" in base["resposta"] and "simulad" not in texto:
                erros.append(f"{onde}: diga que é simulado")
    return erros


def aplicar_redacao(briefing: dict, guardada: dict | None) -> dict:
    """Troca as respostas pelas da IA quando ela escreveu sobre este mesmo texto."""
    if not guardada or guardada.get("entrada") != assinatura(briefing) or conferir_redacao(briefing, guardada):
        return briefing
    partes = {
        parte: [_item(base["pergunta"], texto) for base, texto in zip(briefing[parte], guardada[parte])]
        for parte in PARTES
    }
    return {**briefing, **partes, "autor": "ia", "gerado_em": guardada["gerado_em"]}
