"""O mesmo dia com outros limites de gasto: quanto a permissão dada à IA muda o resultado.

As decisões da IA são as mesmas em todas as linhas. Só muda quanto pode sair sem aprovação, e por isso
quantos casos sobram para o time.
"""

from collections.abc import Callable, Sequence
from dataclasses import replace

from services import corrida
from services.fila import Excecao
from services.premissas import TETOS_COMPARADOS
from services.regras import Regras


def _linha(fila: Sequence[Excecao], teto: float, atual: bool) -> dict:
    feita = corrida.correr(fila)
    return {
        "teto_por_dia": teto,
        "atual": atual,
        "resolvidos": feita["do_agente"] + feita["encerrados"],
        "do_time": feita["do_time"],
        "dias": feita["dias_agente"],
        "horas_time": feita["lados"]["agente"]["horas_time"],
        "recuperado_dia1": feita["dias"][0]["agente"]["recuperado"],
        "gasto": round(sum(e.custo_acao for e in fila if e.liberado), 2),
    }


def comparar(
    do_site: Sequence[Excecao], regras: Regras, simular: Callable[[Regras], Sequence[Excecao]]
) -> dict:
    """Do menor limite para o maior. A linha do limite em uso sai da própria fila do site."""
    em_uso = regras.teto_por_dia
    if regras.problema:  # sem regras válidas, nada sai sozinho com limite nenhum
        return {"limites": [_linha(do_site, em_uso, True)]}
    return {
        "limites": [
            _linha(do_site if teto == em_uso else simular(replace(regras, teto_por_dia=teto)), teto, teto == em_uso)
            for teto in sorted({*TETOS_COMPARADOS, em_uso})
        ]
    }
