import threading
from functools import lru_cache
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse

from repositories import briefing_json
from agente.padroes import VERSAO as VERSAO_DOS_PADROES
from repositories.andamento_json import Andamento
from repositories.padroes_json import ArquivoDePadroes
from repositories.rodada_json import ArquivoDaRodada
from repositories.vagas_ao_vivo import Vagas
from services import analises_na_tela, ao_vivo, briefing, corrida, plano, politica_na_tela, premissas, respostas, simulacao
from services.analises import montar_contexto
from services.analises_na_tela import AnalisesNaTela
from services.causas import analisar_causas
from services.fila import Excecao, dependem_de_pessoa, montar_fila
from services.investigacoes import Investigacoes
from services.leituras import carregar_leituras
from services.operacao import Operacao
from services.pedidos import DadosIndisponiveis, carregar
from services.regras import carregar_regras
from utils.ambiente import carregar_env

carregar_env()

# As rotas só devolvem totais e, por pedido, o código e o que foi decidido. As exceções são o detalhe
# de um caso da lista de hoje (/api/pendencias/{order_id}), que mostra o pedido ao operador, e o e-mail
# que a IA escreveu (`execucao`), que cita o número do pedido e pode citar o produto e a marca.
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
def obter_padroes() -> ArquivoDePadroes:
    return ArquivoDePadroes(VERSAO_DOS_PADROES)


@lru_cache(maxsize=1)
def calcular_acompanhamento(fila: tuple[Excecao, ...]) -> dict:
    return simulacao.simular(fila, carregar_leituras())


@lru_cache(maxsize=1)
def calcular_briefing(fila: tuple[Excecao, ...], achados: ArquivoDePadroes, feito_em: str | None) -> dict:
    """`feito_em` só entra na chave: uma investigação nova refaz o briefing."""
    causas_da_ia = analisar_causas(fila, achados.ultima())
    montado = briefing.montar(fila, respostas.resumo(fila), calcular_acompanhamento(fila), causas_da_ia)
    return briefing.aplicar_redacao(montado, briefing_json.ler_redacao())


@lru_cache(maxsize=1)
def obter_analises() -> AnalisesNaTela:
    return AnalisesNaTela()


@lru_cache(maxsize=1)
def obter_andamento() -> Andamento:
    return Andamento()


@lru_cache(maxsize=1)
def obter_rodada() -> ArquivoDaRodada:
    return ArquivoDaRodada()


@lru_cache(maxsize=1)
def obter_vagas() -> Vagas:
    return Vagas(premissas.AO_VIVO_POR_DIA, premissas.AO_VIVO_POR_VISITANTE)


Dados = Annotated[Operacao, Depends(obter_operacao)]
Guardadas = Annotated[Investigacoes, Depends(obter_investigacoes)]
Leitor = Annotated[AnalisesNaTela, Depends(obter_analises)]
Pagina = Annotated[int, Query(ge=1)]
PorPagina = Annotated[int, Query(ge=1, le=150)]


def fila_da_regra(operacao: Dados) -> tuple[Excecao, ...]:
    """A fila como o cálculo e a regra a montam. É sobre ela que a IA analisa."""
    return operacao.excecoes


FilaDaRegra = Annotated[tuple[Excecao, ...], Depends(fila_da_regra)]


def analises_vigentes(fila: FilaDaRegra, leitor: Leitor) -> dict:
    """A análise da IA por pedido, com as travas de agora."""
    return leitor.ler(fila, carregar_regras())


def fila_da_ia(fila: FilaDaRegra, leitor: Leitor) -> tuple[Excecao, ...]:
    """A fila do site: quem passou nas travas a IA fez; o resto depende de uma pessoa ou aguarda."""
    return leitor.aplicar(fila, carregar_regras())


Analisadas = Annotated[dict, Depends(analises_vigentes)]
FilaDoSite = Annotated[tuple[Excecao, ...], Depends(fila_da_ia)]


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
def resumo(fila: FilaDoSite) -> dict:
    return respostas.resumo(fila)


@app.get("/api/pendencias")
def pendencias(
    fila: FilaDoSite,
    investigacoes: Guardadas,
    analises: Analisadas,
    tipo: Literal["aprovar", "assumir"] | None = None,
    pagina: Pagina = 1,
    por_pagina: PorPagina = 50,
) -> dict:
    return respostas.pendencias(fila, investigacoes.revisao, tipo, pagina, por_pagina, analises)


@app.get("/api/pendencias/{order_id}")
def detalhe_da_pendencia(
    order_id: str, fila: FilaDoSite, investigacoes: Guardadas, analises: Analisadas
) -> dict:
    detalhe = respostas.detalhe_da_pendencia(
        fila, order_id, investigacoes.obter, investigacoes.revisao, analises=analises
    )
    if detalhe is None:
        raise HTTPException(status_code=404, detail="Esse pedido não está na lista de hoje.")
    return {**detalhe, "pode_analisar": ao_vivo.provedor() is not None}


@app.post("/api/pendencias/{order_id}/analise")
def analisar_ao_vivo(
    order_id: str,
    request: Request,
    operacao: Dados,
    fila: FilaDoSite,
    da_regra: FilaDaRegra,
    vagas: Annotated[Vagas, Depends(obter_vagas)],
) -> StreamingResponse:
    """A única rota que chama o modelo. Conta cada passo, uma linha JSON por vez, e não grava a decisão."""
    em_vigor = next((e for e in dependem_de_pessoa(fila) if e.pedido.order_id == order_id), None)
    if em_vigor is None:
        raise HTTPException(status_code=404, detail="Esse pedido não está na lista de hoje.")
    if ao_vivo.provedor() is None:
        raise HTTPException(status_code=503, detail="A análise ao vivo não está ligada neste servidor.")
    # No Vercel, x-real-ip é posto pela plataforma: quem chama não consegue trocar.
    visitante = request.headers.get("x-real-ip") or (request.client.host if request.client else "")
    recusa = vagas.reservar(visitante)
    if recusa:
        raise HTTPException(status_code=429, detail=recusa)
    excecao = next(e for e in da_regra if e.pedido.order_id == order_id)
    contexto = montar_contexto(da_regra, carregar_regras(), rotas=operacao.rotas)
    gasto = round(sum(e.custo_acao for e in fila if e.liberado), 2)
    linhas = ao_vivo.narrar(excecao, em_vigor.decisao.acao, contexto, gasto)
    return StreamingResponse(linhas, media_type="application/x-ndjson", headers={"Cache-Control": "no-store"})


@app.get("/api/liberados")
def liberados(
    fila: FilaDoSite,
    analises: Analisadas,
    dia: Annotated[int | None, Query(ge=1)] = None,
    pagina: Pagina = 1,
    por_pagina: PorPagina = 50,
) -> dict:
    return respostas.liberados_sem_aprovacao(fila, dia, pagina, por_pagina, analises_na_tela.execucoes(analises), analises)


@app.get("/api/acompanhamento")
def acompanhamento(fila: FilaDoSite, pagina: Pagina = 1, por_pagina: PorPagina = 50) -> dict:
    return simulacao.paginar(calcular_acompanhamento(fila), pagina, por_pagina)


@app.get("/api/acompanhamento/casos")
def casos_do_agente(
    fila: FilaDoSite,
    analises: Analisadas,
    pagina: Pagina = 1,
    por_pagina: PorPagina = 50,
) -> dict:
    return simulacao.paginar_casos(
        calcular_acompanhamento(fila), pagina, por_pagina, analises_na_tela.execucoes(analises), analises
    )


@app.get("/api/analises/andamento")
def analises_em_andamento(andamento: Annotated[Andamento, Depends(obter_andamento)]) -> dict:
    return {"pedidos": andamento.pedidos()}


@app.get("/api/analises")
def listar_analises(
    analises: Analisadas,
    rodada: Annotated[ArquivoDaRodada, Depends(obter_rodada)],
    situacao: Literal["passou", "precisa_de_voce"] | None = None,
    trava: str | None = None,
    pagina: Pagina = 1,
    por_pagina: PorPagina = 50,
) -> dict:
    return analises_na_tela.listar(analises, situacao, trava, pagina, por_pagina, rodada.ultima())


@app.get("/api/plano")
def ler_plano(fila: FilaDoSite, leitor: Leitor) -> dict:
    return plano.na_tela(fila, leitor.plano())


@app.get("/api/politica")
def ler_politica(fila: FilaDaRegra, leitor: Leitor, analises: Analisadas) -> dict:
    return politica_na_tela.montar(fila, leitor.politica(), analises)


@app.get("/api/briefing")
def ler_briefing(fila: FilaDoSite, achados: Annotated[ArquivoDePadroes, Depends(obter_padroes)]) -> dict:
    ultima = achados.ultima()
    return calcular_briefing(fila, achados, ultima["feito_em"] if ultima else None)


@app.get("/api/decisoes")
def decisoes(fila: FilaDoSite) -> dict:
    return respostas.decisoes(fila)


@app.get("/api/corrida")
def corrida_ate_zerar(fila: FilaDoSite, leitor: Leitor) -> dict:
    return corrida.correr(fila, leitor.custo_por_caso())


@app.get("/api/limites")
def limites_de_gasto(fila: FilaDaRegra, leitor: Leitor) -> dict:
    return leitor.comparar_limites(fila, carregar_regras())


@app.get("/api/impacto")
def impacto(fila: FilaDoSite) -> dict:
    return respostas.impacto(fila)


@app.get("/api/causas")
def causas(fila: FilaDoSite, achados: Annotated[ArquivoDePadroes, Depends(obter_padroes)]) -> dict:
    return analisar_causas(fila, achados.ultima())


@app.get("/api/premissas")
def listar_premissas() -> dict:
    return {"premissas": premissas.listar(regras=carregar_regras())}
