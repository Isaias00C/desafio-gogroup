import threading
from functools import lru_cache
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse

from repositories import briefing_json
from services import briefing, premissas, respostas, simulacao
from services.causas import analisar_causas
from services.fila import Excecao, montar_fila
from services.investigacoes import Investigacoes
from services.leituras import carregar_leituras
from services.operacao import Operacao
from services.pedidos import DadosIndisponiveis, carregar
from services.regras import carregar_regras
from utils.ambiente import carregar_env

carregar_env()

# As rotas só devolvem totais e, por pedido, o código e o que foi decidido. A exceção é o detalhe de
# um caso da lista de hoje (/api/pendencias/{order_id}), que mostra o pedido ao operador.
app = FastAPI(title="Desafio Gogroup: Operações")


_trava_dos_dados = threading.Lock()


@lru_cache(maxsize=1)
def calcular_operacao() -> Operacao:
    """Lê e calcula na primeira chamada. Se faltarem os dados, tenta de novo na próxima."""
    pedidos, rotas = carregar()
    return Operacao(tuple(montar_fila(pedidos)), rotas)


def obter_operacao() -> Operacao:
    """Uma leitura só, mesmo quando a tela faz várias chamadas ao abrir."""
    with _trava_dos_dados:
        return calcular_operacao()


@lru_cache(maxsize=1)
def obter_investigacoes() -> Investigacoes:
    return Investigacoes()


@lru_cache(maxsize=1)
def calcular_acompanhamento(fila: tuple[Excecao, ...]) -> dict:
    return simulacao.simular(fila, carregar_leituras())


@lru_cache(maxsize=1)
def calcular_briefing(fila: tuple[Excecao, ...]) -> dict:
    montado = briefing.montar(fila, respostas.resumo(fila), calcular_acompanhamento(fila), analisar_causas(fila))
    return briefing.aplicar_redacao(montado, briefing_json.ler_redacao())


Dados = Annotated[Operacao, Depends(obter_operacao)]
Guardadas = Annotated[Investigacoes, Depends(obter_investigacoes)]
Pagina = Annotated[int, Query(ge=1)]
PorPagina = Annotated[int, Query(ge=1, le=150)]


def fila_da_regra(operacao: Dados) -> tuple[Excecao, ...]:
    return operacao.excecoes


def fila_com_ia(operacao: Dados, investigacoes: Guardadas) -> tuple[Excecao, ...]:
    """A mesma fila, com a decisão da IA nos pedidos já investigados."""
    return investigacoes.aplicar(operacao.excecoes)


FilaDaRegra = Annotated[tuple[Excecao, ...], Depends(fila_da_regra)]
FilaComIA = Annotated[tuple[Excecao, ...], Depends(fila_com_ia)]


@app.exception_handler(DadosIndisponiveis)
def responder_sem_dados(_: Request, erro: DadosIndisponiveis) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(erro)})


@app.get("/api/health")
def health() -> dict[str, str]:
    """O servidor está de pé mesmo sem regras válidas, mas aí nada que gaste dinheiro sai sozinho."""
    problema = carregar_regras().problema
    if problema:
        return {"status": "ok", "regras": "invalidas", "aviso": f"Nada é liberado sem aprovação: {problema}."}
    return {"status": "ok", "regras": "ok"}


@app.get("/api/resumo")
def resumo(fila: FilaDaRegra) -> dict:
    return respostas.resumo(fila)


@app.get("/api/pendencias")
def pendencias(
    fila: FilaDaRegra,
    investigacoes: Guardadas,
    tipo: Literal["aprovar", "assumir"] | None = None,
    pagina: Pagina = 1,
    por_pagina: PorPagina = 50,
) -> dict:
    return respostas.pendencias(fila, investigacoes.revisao, tipo, pagina, por_pagina)


@app.get("/api/pendencias/{order_id}")
def detalhe_da_pendencia(order_id: str, fila: FilaDaRegra, investigacoes: Guardadas) -> dict:
    detalhe = respostas.detalhe_da_pendencia(fila, order_id, investigacoes.obter, investigacoes.revisao)
    if detalhe is None:
        raise HTTPException(status_code=404, detail="Esse pedido não está na lista de hoje.")
    return detalhe


@app.get("/api/liberados")
def liberados(
    fila: FilaDaRegra,
    dia: Annotated[int | None, Query(ge=1)] = None,
    pagina: Pagina = 1,
    por_pagina: PorPagina = 50,
) -> dict:
    return respostas.liberados_sem_aprovacao(fila, dia, pagina, por_pagina)


@app.get("/api/acompanhamento")
def acompanhamento(fila: FilaDaRegra, pagina: Pagina = 1, por_pagina: PorPagina = 50) -> dict:
    return simulacao.paginar(calcular_acompanhamento(fila), pagina, por_pagina)


@app.get("/api/acompanhamento/casos")
def casos_do_agente(fila: FilaDaRegra, pagina: Pagina = 1, por_pagina: PorPagina = 50) -> dict:
    return simulacao.paginar_casos(calcular_acompanhamento(fila), pagina, por_pagina)


@app.get("/api/briefing")
def ler_briefing(fila: FilaDaRegra) -> dict:
    return calcular_briefing(fila)


@app.get("/api/decisoes")
def decisoes(fila: FilaComIA) -> dict:
    return respostas.decisoes(fila)


@app.get("/api/impacto")
def impacto(fila: FilaDaRegra) -> dict:
    return respostas.impacto(fila)


@app.get("/api/causas")
def causas(fila: FilaDaRegra) -> dict:
    return analisar_causas(fila)


@app.get("/api/premissas")
def listar_premissas() -> dict:
    return {"premissas": premissas.listar(regras=carregar_regras())}
