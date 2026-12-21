"""O plano do dia: a IA reparte as vagas do time entre os tipos de problema, na ordem que escolher.

O código garante o mínimo: as vagas reservadas aos atrasos longos vêm antes, a soma cabe no dia e o plano
não pode recuperar bem menos do que a ordem padrão. Dentro de cada tipo, a ordem continua a da fila.
"""

import re
from collections import Counter
from collections.abc import Mapping, Sequence

from services import padroes
from services.envio_automatico import atraso_longo_sem_entrega
from services.esforco import NIVEIS
from services.fila import Excecao, dependem_de_pessoa, organizar, precisam_de_pessoa, somar_recuperavel
from services.premissas import CAPACIDADE_DIA, PISO_DO_PLANO
from utils import rotulos

FAIXAS = (10, 30, 60, 120)  # quanto rendem os primeiros casos de cada tipo
TAMANHO_DO_MOTIVO = 200
TAMANHO_DO_RESUMO = 300
_NUMERO = re.compile(r"\d")
_CODIGO = re.compile(r"\b[a-z]+_[a-z_]+\b")

Frentes = Sequence[Mapping]  # {"grupo", "vagas"} e, no registro, "motivo"


def _dia_padrao(fila: Sequence[Excecao]) -> list[Excecao]:
    return dependem_de_pessoa(organizar(fila))


def vagas_livres(fila: Sequence[Excecao]) -> int:
    """O que sobra do dia depois da reserva dos atrasos longos, sem passar do que há para fazer."""
    return sum(not e.reserva_atraso for e in _dia_padrao(fila))


def _disputam(fila: Sequence[Excecao]) -> list[Excecao]:
    """O que depende de uma pessoa e não entrou pela reserva de hoje, na ordem da fila."""
    na_reserva = {e.pedido.order_id for e in _dia_padrao(fila) if e.reserva_atraso}
    casos = [e for e in precisam_de_pessoa(fila) if e.pedido.order_id not in na_reserva]
    return sorted(casos, key=lambda e: e.ordem_valor)


def grupos(fila: Sequence[Excecao], causas: Sequence[Mapping] = ()) -> list[dict]:
    """O que o agente vê de cada tipo de problema: só totais. `causas` são as que ele mesmo apontou."""
    por_tipo: dict[str, list[Excecao]] = {}
    for e in _disputam(fila):
        por_tipo.setdefault(e.pedido.tipo, []).append(e)
    do_padrao = Counter(e.pedido.tipo for e in _dia_padrao(fila) if not e.reserva_atraso)
    linhas = []
    for tipo, casos in por_tipo.items():
        pedidos = [e.pedido for e in casos]
        linhas.append({
            "grupo": tipo,
            "casos": len(casos),
            "vagas_no_padrao": do_padrao[tipo],
            "recuperavel": somar_recuperavel(casos),
            "em_risco": round(sum(e.risco.total for e in casos), 2),
            "primeiros": {n: somar_recuperavel(casos[:n]) for n in FAIXAS if n <= len(casos)},
            "sem_entrega": sum(not p.entregue for p in pedidos),
            "atraso_longo": sum(atraso_longo_sem_entrega(p) for p in pedidos),
            "simples": sum(e.complexidade == NIVEIS.index("simples") for e in casos),
            "complexos": sum(e.complexidade == NIVEIS.index("complexa") for e in casos),
            "causas": [
                {"causa": " e ".join(c["filtros"].values()), "casos": n}
                for c in causas
                if c["tipo"] == tipo and (n := len(padroes.membros(pedidos, tipo, c["filtros"])))
            ],
        })
    return sorted(linhas, key=lambda linha: -linha["recuperavel"])


def aplicar(fila: Sequence[Excecao], frentes: Frentes) -> list[Excecao]:
    return organizar(fila, [(f["grupo"], f["vagas"]) for f in frentes])


def medir(fila: Sequence[Excecao], frentes: Frentes) -> dict:
    """Um dia do time com o plano e com a ordem padrão."""

    def retrato(dia: Sequence[Excecao]) -> dict:
        return {
            "recuperavel": somar_recuperavel(dia),
            "em_risco": round(sum(e.risco.total for e in dia), 2),
            "sem_entrega": sum(not e.pedido.entregue for e in dia),
        }

    return {"plano": retrato(dependem_de_pessoa(aplicar(fila, frentes))), "padrao": retrato(_dia_padrao(fila))}


def rende_o_minimo(medida: Mapping) -> bool:
    padrao = medida["padrao"]["recuperavel"]
    return padrao <= 0 or medida["plano"]["recuperavel"] >= PISO_DO_PLANO * padrao


def conferir_vagas(fila: Sequence[Excecao], frentes: object) -> list[str]:
    """Problemas da distribuição, em frases que servem de correção."""
    if not isinstance(frentes, list) or not frentes:
        return ["frentes precisa ser uma lista com ao menos um grupo"]
    casos = {g["grupo"]: g["casos"] for g in grupos(fila)}
    livres, soma, vistos, erros = vagas_livres(fila), 0, set(), []
    for frente in frentes:
        grupo, vagas = (frente.get("grupo"), frente.get("vagas")) if isinstance(frente, dict) else (None, None)
        if not isinstance(grupo, str) or grupo not in casos:
            erros.append(f"o grupo {grupo} não está na lista")
        elif grupo in vistos:
            erros.append(f"o grupo {grupo} aparece duas vezes")
        elif not isinstance(vagas, int) or isinstance(vagas, bool) or not 1 <= vagas <= casos[grupo]:
            erros.append(f"as vagas de {grupo} precisam ser um inteiro de 1 a {casos[grupo]}")
        else:
            soma += vagas
            vistos.add(grupo)
    if not erros and soma != livres:
        erros.append(f"as vagas somam {soma}; precisam somar {livres}")
    return erros


def conferir(fila: Sequence[Excecao], frentes: object, resumo: object) -> list[str]:
    """O plano para registrar: a distribuição, os textos e o piso de valor."""
    erros = conferir_vagas(fila, frentes)
    if erros:
        return erros
    textos = [("resumo", resumo, TAMANHO_DO_RESUMO)]
    textos += [(f"motivo de {f['grupo']}", f.get("motivo"), TAMANHO_DO_MOTIVO) for f in frentes]
    for nome, texto, maximo in textos:
        if not isinstance(texto, str) or not 0 < len(texto.strip()) <= maximo:
            erros.append(f"{nome} precisa ser um texto de até {maximo} caracteres")
        elif _NUMERO.search(texto):
            erros.append(f"{nome}: não escreva números, o sistema mostra")
        elif _CODIGO.search(texto):
            erros.append(f"{nome}: escreva o nome do grupo por extenso, sem código")
    if not rende_o_minimo(medir(fila, frentes)):
        erros.append(
            f"o plano recupera menos de {PISO_DO_PLANO:.0%} do que a ordem padrão: dê mais vagas ao que mais recupera"
        )
    return erros


def vale(fila: Sequence[Excecao], frentes: Frentes) -> bool:
    """O plano guardado ainda serve para a fila de agora? A vaga que um tipo não usa volta para a ordem padrão."""
    return bool(frentes) and rende_o_minimo(medir(fila, frentes))


def na_tela(fila: Sequence[Excecao], guardado: Mapping | None) -> dict:
    """A resposta de GET /api/plano. `fila` já é a do site, com o plano aplicado se ele vale."""
    hoje = dependem_de_pessoa(fila)
    do_plano = [e for e in hoje if e.ordem_plano is not None]
    base = {"capacidade_dia": CAPACIDADE_DIA, "reserva_atraso": sum(e.reserva_atraso for e in hoje)}
    if not guardado or not do_plano:
        return {**base, "plano": None}
    frentes = []
    for f in guardado["frentes"]:
        casos = [e for e in do_plano if e.pedido.tipo == f["grupo"]]
        if casos:
            frentes.append({
                "grupo": f["grupo"],
                "rotulo": rotulos.TIPOS[f["grupo"]],
                "vagas": len(casos),
                "motivo": f["motivo"],
                "recuperavel": somar_recuperavel(casos),
            })
    return {
        **base,
        "plano": {
            "resumo": guardado["resumo"],
            "feito_em": guardado["feito_em"],
            "modelo": guardado.get("modelo"),
            "simulacoes": guardado.get("simulacoes", 0),
            "frentes": frentes,
            "recuperavel": somar_recuperavel(hoje),
            "recuperavel_padrao": somar_recuperavel(_dia_padrao(fila)),
        },
    }
