"""A resposta de GET /api/politica: o que a IA decidiu para cada grupo, no que deu e o placar. Só totais, sem pedido."""

from collections import Counter
from collections.abc import Mapping, Sequence

from services import placar, politica
from services.decisao import rotulo_da_acao
from services.fila import Excecao


def _mensagens(diretriz: Mapping, usadas: Counter, tipo: str) -> list[dict]:
    """Os modelos de e-mail das ações em uso, com as lacunas à mostra."""
    return [
        {
            "acao_rotulo": rotulo_da_acao(acao, tipo),
            "destinatario": politica.DESTINATARIO[acao],
            "assunto": modelo["assunto"],
            "texto": modelo["texto"],
        }
        for acao, modelo in diretriz["mensagens"].items() if acao in usadas and acao in politica.DESTINATARIO
    ]


def _grupo(codigo: str, casos: Sequence[Excecao], da_ia: Mapping, vistas: Mapping[str, dict]) -> dict:
    tipo, situacao, causa = codigo.split("|", 2)
    diretriz = da_ia["diretrizes"].get(codigo)
    base = {
        "codigo": codigo,
        "rotulo": politica.rotulo_do_grupo(codigo),
        "casos": len(casos),
        "valor_em_risco": round(sum(e.risco.total for e in casos), 2),
        "tem_causa": causa != politica.SEM_CAUSA,
    }
    if diretriz is None:
        return {**base, "diretriz": None}
    usadas = Counter(politica.acao_no_pedido(e, diretriz) for e in casos)
    achadas = [vistas[e.pedido.order_id] for e in casos if e.pedido.order_id in vistas]
    return {
        **base,
        "diretriz": {
            "acao_rotulo": rotulo_da_acao(diretriz["acao"], tipo),
            "reembolsar_ate": diretriz["reembolsar_ate"] or None,
            "reembolsos": usadas["reembolsar"] if diretriz["acao"] != "reembolsar" else 0,
            "cuidados": [politica.CUIDADOS[c].rotulo for c in diretriz["cuidados"]],
            "quem": diretriz["quem"],
            "confianca": diretriz["confianca"],
            "motivo": diretriz["motivo"],
            "mensagens": _mensagens(diretriz, usadas, tipo),
        },
        # No que deu, contando as análises individuais, que valem mais do que a diretriz.
        "resolvidos": sum(v["situacao"] == "passou" for v in achadas),
        "para_pessoa": sum(v["situacao"] != "passou" for v in achadas),
        "individuais": sum(v["origem"] != politica.ORIGEM for v in achadas),
    }


def montar(fila: Sequence[Excecao], da_ia: Mapping | None, vistas: Mapping[str, dict]) -> dict:
    """`fila` é a da regra, que só serve de comparação."""
    if da_ia is None:
        return {"politica": None, "grupos": [], "placar": None}
    grupos = [_grupo(codigo, casos, da_ia, vistas) for codigo, casos in politica.agrupar(fila, da_ia["causas"]).items()]
    return {
        "politica": {
            **{campo: da_ia.get(campo) for campo in ("feito_em", "modelo", "provedor", "simulacoes", "custo_usd")},
            "diretrizes": len(da_ia["diretrizes"]),
        },
        "grupos": sorted(grupos, key=lambda g: (-g["valor_em_risco"], g["codigo"])),
        "placar": placar.comparar(fila, da_ia),
    }
