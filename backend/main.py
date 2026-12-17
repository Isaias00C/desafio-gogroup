import os
import threading
from functools import lru_cache
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse

import premissas
import respostas
from ambiente import carregar_env
from causas import analisar_causas
from consultas import Operacao, encontrar
from dados import DadosIndisponiveis, carregar
from fila import Excecao, montar_fila
from investigacoes import Investigacoes, Recusada, responder

carregar_env()

app = FastAPI(title="Desafio Gogroup: Operações")


_trava_dos_dados = threading.Lock()


def obter_operacao() -> Operacao:
    """Uma leitura só, mesmo quando a tela faz várias chamadas ao abrir."""
    with _trava_dos_dados:
        return calcular_operacao()


@lru_cache(maxsize=1)
def calcular_operacao() -> Operacao:
    """Lê e calcula na primeira chamada. Se faltarem os dados, tenta de novo na próxima."""
    pedidos, rotas = carregar()
    return Operacao(tuple(montar_fila(pedidos)), rotas)


@lru_cache(maxsize=1)
def obter_investigacoes() -> Investigacoes:
    return Investigacoes()


Dados = Annotated[Operacao, Depends(obter_operacao)]
Guardadas = Annotated[Investigacoes, Depends(obter_investigacoes)]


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


@app.exception_handler(Recusada)
def responder_recusa(_: Request, erro: Recusada) -> JSONResponse:
    cabecalhos = {"Retry-After": str(erro.esperar_segundos)} if erro.esperar_segundos else None
    return JSONResponse(status_code=erro.status, content={"detail": erro.detalhe}, headers=cabecalhos)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/resumo")
def resumo(fila: FilaDaRegra) -> dict:
    return respostas.resumo(fila)


@app.get("/api/excecoes")
def excecoes(
    fila: FilaComIA,
    pagina: Annotated[int, Query(ge=1)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=100)] = 25,
    busca: str | None = None,
    tipo: str | None = None,
    status: str | None = None,
    marca: str | None = None,
    transportadora: str | None = None,
    uf: str | None = None,
    decisao: str | None = None,
    tratar_hoje: bool | None = None,
    ordenar: Literal[
        "posicao", "valor_em_risco", "valor_recuperavel", "valor", "data_abertura", "dias_atraso"
    ] = "posicao",
    direcao: Literal["asc", "desc"] = "asc",
) -> dict:
    filtros = {
        "tipo": tipo,
        "status": status,
        "marca": marca,
        "transportadora": transportadora,
        "uf": uf,
        "decisao": decisao,
    }
    return respostas.listar(fila, pagina, por_pagina, busca, filtros, tratar_hoje, ordenar, direcao)


@app.get("/api/excecoes/filtros")
def filtros(fila: FilaComIA) -> dict:
    return respostas.filtros(fila)


@app.get("/api/excecoes/{order_id}")
def detalhe(order_id: str, operacao: Dados, investigacoes: Guardadas) -> dict:
    excecao = _encontrar(operacao, order_id)
    guardada = investigacoes.obter(excecao)
    if guardada is None:
        return respostas.detalhe(excecao)
    [com_ia] = investigacoes.aplicar([excecao])
    return respostas.detalhe(com_ia, responder(guardada, excecao, do_cache=True))


@app.post("/api/excecoes/{order_id}/investigar")
def investigar(order_id: str, request: Request, operacao: Dados, investigacoes: Guardadas) -> dict:
    return investigacoes.investigar(_encontrar(operacao, order_id), operacao, _ip(request))


def _encontrar(operacao: Operacao, order_id: str) -> Excecao:
    excecao = encontrar(operacao, order_id)
    if excecao is None:
        raise HTTPException(status_code=404, detail="Pedido não encontrado.")
    return excecao


def _ip(request: Request) -> str:
    """No Vercel, o IP do visitante vem num cabeçalho que a plataforma escreve.

    Fora dele, o cabeçalho pode ser forjado e vale o endereço da conexão.
    """
    encaminhado = request.headers.get("x-forwarded-for") if os.environ.get("VERCEL") else None
    if encaminhado:
        return encaminhado.split(",")[0].strip()
    return request.client.host if request.client else "desconhecido"


@app.get("/api/decisoes")
def decisoes(fila: FilaComIA) -> dict:
    return respostas.decisoes(fila)


@app.get("/api/envios")
def envios(
    fila: FilaDaRegra,
    situacao: Literal["enviado", "pessoa"] = "enviado",
    pagina: Annotated[int, Query(ge=1)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=100)] = 25,
    faixa: Literal["sem_atraso", "de_1_a_2", "de_3_a_5", "de_6_a_10", "mais_de_10"] | None = None,
    acao: Literal["cobrar_transportadora", "confirmar_endereco", "avisar_cliente", "lembrar_pagamento"] | None = None,
) -> dict:
    return respostas.listar_envios(fila, situacao, pagina, por_pagina, faixa, acao)


@app.get("/api/impacto")
def impacto(fila: FilaDaRegra) -> dict:
    return respostas.impacto(fila)


@app.get("/api/causas")
def causas(fila: FilaDaRegra) -> dict:
    return analisar_causas(fila)


@app.get("/api/premissas")
def listar_premissas() -> dict:
    return {"premissas": premissas.listar()}
