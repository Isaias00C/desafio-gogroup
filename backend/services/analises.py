"""A análise da IA por pedido: a amostra, o que fica guardado e o desfecho depois das travas.

É ela que manda na fila do site (`services.fila_da_ia`). `executado` quer dizer que passou nas travas e a
IA fez; `barrado`, que vai para uma pessoa. O envio é simulado e registrado por `fechar`: nenhum e-mail sai
e nenhum modelo é chamado de novo.
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from functools import lru_cache
from itertools import zip_longest

from agente import analise, executor
from agente.laco import TEMPO_LIMITE, Conversar
from agente.roteador import Medidor
from agente.validacao import campos_reprovados
from repositories.analises_json import ArquivoDeAnalises
from repositories.execucoes_json import ArquivoDeExecucoes
from services import politica, travas
from services.decisao import REQUER_APROVACAO
from services.envio_automatico import classificar
from services.fila import Excecao
from services.operacao import Operacao
from services.pedidos import Pedido, Rotas
from services.liberacao import outra_impressora
from services.premissas import STATUS_DE_ESPERA
from services.regras import Regras
from services.risco import TIPOS_DE_ATRASO

COMO_SAI = {"enviado": "mensagem", "esperando": "acompanhamento", "nao_enviado": "registro"}
COM_ENVIO = frozenset({"mensagem", "reembolso"})  # os jeitos de sair que mandam algo


@dataclass(frozen=True)
class Contexto:
    """O que as travas e os fatos precisam além do próprio caso."""

    regras: Regras
    ja_reenviados: frozenset[str] = frozenset()
    ja_enviados: frozenset[str] = frozenset()  # pelo executor: não se registra outro envio
    operacao: Operacao | None = None  # só para analisar: o que a IA pode consultar
    politica: dict | None = None  # decide o que não tem análise individual


def montar_contexto(
    fila: Sequence[Excecao], regras: Regras, execucoes: ArquivoDeExecucoes | None = None, rotas: Rotas | None = None,
    politica: dict | None = None,
) -> Contexto:
    """`rotas` só é preciso para analisar: sem elas, a IA decide sem poder consultar mais dados."""
    enviados = {
        order_id: feito.get("acao")
        for order_id, feito in (execucoes or ArquivoDeExecucoes(executor.VERSAO)).ler().items()
        if feito.get("resultado") == "enviado"
    }
    reenviados = frozenset(order_id for order_id, acao in enviados.items() if acao in travas.REENVIOS)
    operacao = Operacao(tuple(fila), rotas) if rotas is not None else None
    return Contexto(regras, reenviados, frozenset(enviados), operacao, politica)


def fatos_do_caso(excecao: Excecao, contexto: Contexto) -> str:
    p = excecao.pedido
    evitar = p.maquina if outra_impressora(p, "refazer_personalizacao", contexto.regras) else None
    if "refazer_personalizacao" not in [o.acao for o in excecao.opcoes]:
        evitar = None
    return analise.fatos(excecao, evitar)


def _assinatura(texto_dos_fatos: str) -> str:
    """Muda quando muda algo que a IA leu."""
    return hashlib.sha256(texto_dos_fatos.encode()).hexdigest()[:16]


def _agora() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ja_gasto(guardadas: Mapping[str, dict]) -> float:
    """O que já saiu, em todas as rodadas. A fila é a foto de um dia só: o teto não recomeça com o calendário."""
    return round(sum(g["envio"]["custo"] for g in guardadas.values() if g.get("envio")), 2)


def _sem_envios(guardadas: Mapping[str, dict]) -> dict[str, dict]:
    """Como se nada tivesse saído ainda: para comparar limites de gasto a partir do mesmo ponto."""
    return {o: {campo: valor for campo, valor in g.items() if campo != "envio"} for o, g in guardadas.items()}


# Amostra

def _tem(e: Excecao, *acoes: str) -> bool:
    return any(o.acao in acoes for o in e.opcoes)


def _custo(e: Excecao, *acoes: str) -> float | None:
    return next((o.custo for o in e.opcoes if o.acao in acoes), None)


def _casos_das_travas(contexto: Contexto):
    """Um exemplo de cada situação que uma trava ou proteção pega, pelas opções do pedido."""
    r = contexto.regras
    abaixo = lambda e: e.risco.total <= r.limite_valor_em_risco
    gasta = lambda e: any(o.acao in REQUER_APROVACAO for o in e.opcoes)

    def reembolso(e: Excecao, acima: bool) -> bool:
        custo = _custo(e, "reembolsar")
        return abaixo(e) and custo is not None and (custo > r.limite_reembolso) == acima

    def reenvio(e: Excecao, acima: bool) -> bool:
        custo = _custo(e, *travas.REENVIOS)
        return abaixo(e) and custo is not None and (custo > r.limite_por_acao) == acima

    return [
        lambda e: not abaixo(e),
        lambda e: reembolso(e, True),
        lambda e: reembolso(e, False),
        lambda e: reenvio(e, True),
        lambda e: reenvio(e, False),
        lambda e: abaixo(e) and gasta(e) and e.pedido.status == "em_analise",
        lambda e: (e.pedido.sku, e.pedido.lote) in r.lotes_bloqueados and e.pedido.tipo == "vazamento_produto",
        lambda e: e.pedido.tipo in TIPOS_DE_ATRASO and _tem(e, "reenviar"),
        lambda e: abaixo(e) and any(o.acao in REQUER_APROVACAO and o.valor_recuperavel <= 0 for o in e.opcoes),
        lambda e: e.pedido.alarme_falso,
        lambda e: e.pedido.status == STATUS_DE_ESPERA.get(e.decisao.acao),
        lambda e: any(
            classificar(e.pedido, o.acao, o.valor_recuperavel) == "nao_enviado" for o in e.opcoes
        ),
        lambda e: e.pedido.order_id in contexto.ja_reenviados,
        lambda e: _tem(e, "refazer_personalizacao") and e.pedido.maquina == r.impressora_com_falha,
    ]


def _faixa_de_risco(e: Excecao, limite: float) -> int:
    return 2 if e.risco.total > limite else int(e.risco.total > limite / 3)


def amostra(fila: Sequence[Excecao], maximo: int, contexto: Contexto) -> list[Excecao]:
    """Sempre a mesma para a mesma fila, e a menor é o começo da maior.

    Primeiro um caso de cada situação que trava; depois, um de cada tipo e faixa de risco (os alarmes
    falsos à parte), em rodadas.
    """
    # A ordem pelo hash do número espalha a escolha sem depender de sorteio nem do valor.
    embaralhada = sorted(fila, key=lambda e: hashlib.sha256(e.pedido.order_id.encode()).hexdigest())
    escolhidos: dict[str, Excecao] = {}
    for pega in _casos_das_travas(contexto):
        achado = next((e for e in embaralhada if e.pedido.order_id not in escolhidos and pega(e)), None)
        if achado:
            escolhidos[achado.pedido.order_id] = achado
    grupos: dict[tuple[str, bool, int], list[Excecao]] = {}
    for e in embaralhada:
        if e.pedido.order_id not in escolhidos:
            faixa = _faixa_de_risco(e, contexto.regras.limite_valor_em_risco)
            chave = (e.pedido.tipo, e.pedido.alarme_falso, faixa)
            grupos.setdefault(chave, []).append(e)
    rodadas = zip_longest(*(grupos[chave] for chave in sorted(grupos)))
    em_rodadas = [e for rodada in rodadas for e in rodada if e is not None]
    return [*escolhidos.values(), *em_rodadas][: max(0, maximo)]


# Desfecho

@lru_cache(maxsize=4096)
def _conferir(guardada: str, pedido: Pedido, conhecido: str) -> tuple[str, ...]:
    """Os campos que a conferência reprova. É a parte lenta, e os limites de gasto não mudam o resultado."""
    return tuple(campos_reprovados(json.loads(guardada), pedido, conhecido, analise.DESTINATARIO))


def desfecho(excecao: Excecao, guardada: dict, contexto: Contexto, gasto_do_dia: float) -> dict:
    """O que acontece com a decisão guardada, pelas travas de agora."""
    p, acao = excecao.pedido, guardada["acao"]
    opcao = next((o for o in excecao.opcoes if o.acao == acao), None)
    mensagem = guardada.get("mensagem") or {}
    textos = [guardada.get("diagnostico"), guardada.get("justificativa"), mensagem.get("assunto"), mensagem.get("texto")]
    textos.append(guardada.get("motivo_para_pessoa"))
    barreiras = travas.aplicar(
        excecao,
        acao,
        guardada.get("confianca"),
        [t for t in textos if t],
        contexto.regras,
        p.order_id in contexto.ja_reenviados,
        gasto_do_dia,
        ia_passou=bool(guardada.get("passar_para_pessoa")),
    )
    envio = guardada.get("envio")
    ja_saiu = envio and envio.get("acao", acao) == acao
    if envio and not ja_saiu:
        barreiras.append(travas.Trava("ja_enviado"))
    # A conferência pode ter ficado mais exigente depois que a resposta foi gravada.
    reprovados = []
    if acao and any(textos):
        conhecido = f"{fatos_do_caso(excecao, contexto)}\n{guardada.get('consultado') or ''}"
        sem_envio = {campo: valor for campo, valor in guardada.items() if campo != "envio"}
        reprovados = list(_conferir(json.dumps(sem_envio, ensure_ascii=False, sort_keys=True), p, conhecido))
    if reprovados:
        barreiras.append(travas.Trava("texto_reprovado"))
    if ja_saiu:
        barreiras = []  # o que já saiu não volta atrás nem é pedido de novo a uma pessoa
    codigos = {t.codigo for t in barreiras}
    barrado_por = como = None
    if barreiras:
        if codigos & {"resposta_reprovada", "texto_reprovado"}:
            barrado_por = "conferencia"
        else:
            barrado_por = "ia" if codigos <= travas.DA_IA else "trava"
    elif acao == "encerrar_alarme_falso":
        como = "encerramento"
    elif acao == "reembolsar":
        como = "reembolso"
    elif acao in REQUER_APROVACAO:
        como = "mensagem"
    else:
        como = COMO_SAI.get(classificar(p, acao, opcao.valor_recuperavel), "mensagem")
    return {
        "resultado": "barrado" if barreiras else "executado",
        "barrado_por": barrado_por,
        "travas": [{**asdict(t), "rotulo": t.rotulo} for t in barreiras],
        "campos_reprovados": reprovados,
        "como": como,
        "valor_em_risco": excecao.risco.total,
        "valor_recuperavel": opcao.valor_recuperavel if opcao else None,
        "custo_acao": opcao.custo if opcao else None,
    }


def decidir(excecao: Excecao, contexto: Contexto, conversar: Conversar, tempo_limite: float) -> dict:
    """Pede a decisão ao modelo, com o provedor, os tokens e o custo dela. Não grava nem aplica as travas."""
    medidor = Medidor(conversar)
    decisao = analise.analisar(excecao, fatos_do_caso(excecao, contexto), medidor, tempo_limite, contexto.operacao)
    return {**medidor.registro(), **decisao}


class Analises:
    def __init__(self, rotulo: str = "", gravar_no_blob: bool = False) -> None:
        self._arquivo = ArquivoDeAnalises(analise.VERSAO, rotulo, gravar_no_blob)

    def enviar(self) -> None:
        """Manda ao Blob o que ainda está só na memória."""
        self._arquivo.enviar()

    def _vigente(self, guardadas: dict[str, dict], excecao: Excecao, contexto: Contexto) -> dict | None:
        """A análise feita sobre os fatos de agora. A que falhou não conta: é refeita."""
        guardada = guardadas.get(excecao.pedido.order_id)
        if not guardada or guardada.get("resultado") == "falhou":
            return None
        if guardada.get("origem") == politica.ORIGEM and not guardada.get("envio"):
            return None  # da política só fica guardado o que já saiu; o resto segue a política de agora
        return guardada if guardada.get("assinatura") == _assinatura(fatos_do_caso(excecao, contexto)) else None

    def pendentes(self, casos: Sequence[Excecao], contexto: Contexto, reprovadas: bool = False) -> list[Excecao]:
        """Sem análise que valha. Com `reprovadas`, também os casos em que a conferência recusou as respostas."""
        guardadas = self._arquivo.ler()

        def falta(excecao: Excecao) -> bool:
            guardada = self._vigente(guardadas, excecao, contexto)
            return guardada is None or (reprovadas and bool(guardada.get("reprovada")))

        return [e for e in casos if falta(e)]

    def _base(self, excecao: Excecao, contexto: Contexto) -> dict:
        anterior = self._arquivo.ler().get(excecao.pedido.order_id) or {}
        return {
            # O que saiu não sai de novo. A ação do envio fica para comparar com a decisão nova.
            **({"envio": {"acao": anterior.get("acao"), **anterior["envio"]}} if anterior.get("envio") else {}),
            "versao": analise.VERSAO,
            "assinatura": _assinatura(fatos_do_caso(excecao, contexto)),
            "feito_em": _agora(),
            "acao_regra": excecao.decisao.acao,
        }

    def analisar(
        self, excecao: Excecao, contexto: Contexto, conversar: Conversar, tempo_limite: float = TEMPO_LIMITE
    ) -> dict:
        """Pede a decisão ao modelo e grava. O desfecho é calculado por `fechar`."""
        decisao = decidir(excecao, contexto, conversar, tempo_limite)
        guardada = {
            **self._base(excecao, contexto),
            **decisao,
            "concorda_com_regra": decisao["acao"] == excecao.decisao.acao if decisao["acao"] else None,
        }
        self._arquivo.guardar(excecao.pedido.order_id, guardada)
        return guardada

    def registrar_falha(self, excecao: Excecao, contexto: Contexto, barrado_por: str, erro: str) -> None:
        """O caso em que o lote parou: `barrado_por` é `cota` ou `falha`. Volta a ser pedido na próxima vez."""
        self._arquivo.guardar(excecao.pedido.order_id, {
            **self._base(excecao, contexto),
            "resultado": "falhou",
            "barrado_por": barrado_por,
            "erro": erro,
            "travas": [],
            "acao": None,
            "valor_em_risco": excecao.risco.total,
        })

    def guardadas(self) -> dict[str, dict]:
        """Tudo o que está no arquivo. O mesmo dicionário enquanto o arquivo não muda."""
        return self._arquivo.ler()

    def _decisao(self, guardadas: dict[str, dict], e: Excecao, contexto: Contexto) -> tuple[Excecao, dict | None]:
        """A análise individual, se houver; senão, a diretriz do grupo. O caso volta com o custo da ação decidida."""
        guardada = self._vigente(guardadas, e, contexto)
        # Uma análise que a conferência reprovou não decide nada: o caso segue a política, se houver.
        if guardada is not None and not (guardada.get("reprovada") and contexto.politica):
            if guardada.get("origem") == politica.ORIGEM:
                e = politica.com_custo(e, guardada["acao"], guardada["custo_acao"])
            return e, guardada
        pronto = politica.preparar(e, contexto.politica)
        if pronto is None:
            return e, guardada
        decisao = politica.decisao_do_pedido(pronto, contexto.politica)
        anterior = guardadas.get(e.pedido.order_id) or {}
        # Uma análise que caducou pode já ter mandado algo: o envio continua valendo.
        envio = {"envio": {"acao": anterior.get("acao"), **anterior["envio"]}} if anterior.get("envio") else {}
        base = {"versao": analise.VERSAO, "assinatura": _assinatura(fatos_do_caso(e, contexto)), **envio}
        return pronto[0], {**base, **decisao}

    def avaliar(
        self, fila: Sequence[Excecao], contexto: Contexto, do_zero: bool = False
    ) -> list[tuple[Excecao, dict]]:
        """As travas em tudo o que ainda vale, na ordem de prioridade, somando o teto do dia. Não grava.

        Com `do_zero`, ignora os envios já registrados.
        """
        guardadas = self._arquivo.ler()
        if do_zero:
            guardadas = _sem_envios(guardadas)
        gasto, avaliadas = _ja_gasto(guardadas), []
        for e in sorted(fila, key=lambda e: e.ordem_valor):
            e, guardada = self._decisao(guardadas, e, contexto)
            if guardada is None:
                continue
            enviado = bool(guardada.get("envio"))  # já contou no gasto
            final = {**guardada, **desfecho(e, guardada, contexto, 0.0 if enviado else gasto)}
            if not enviado and final["resultado"] == "executado" and final["acao"] in REQUER_APROVACAO:
                gasto = round(gasto + final["custo_acao"], 2)
            avaliadas.append((e, final))
        return avaliadas

    def fechar(
        self, fila: Sequence[Excecao], contexto: Contexto, registrar_envios: bool = False
    ) -> list[tuple[Excecao, dict]]:
        """`avaliar`, gravando o desfecho de agora e, se pedido, o envio simulado do que passou."""
        avaliadas = self.avaliar(fila, contexto)
        if registrar_envios:
            for e, final in avaliadas:
                sai = final["resultado"] == "executado" and final["como"] in COM_ENVIO
                if sai and not final.get("envio") and e.pedido.order_id not in contexto.ja_enviados:
                    final["envio"] = {
                        "modo": "simulado",
                        "acao": final["acao"],
                        "registrado_em": _agora(),
                        "custo": final["custo_acao"] if final["acao"] in REQUER_APROVACAO else 0.0,
                    }
        guardadas = self._arquivo.ler()
        self._arquivo.guardar_varios({
            e.pedido.order_id: final for e, final in avaliadas
            if final != guardadas.get(e.pedido.order_id)
            and (final.get("origem") != politica.ORIGEM or final.get("envio"))
        })
        return avaliadas

    def falhas(self) -> dict[str, dict]:
        return {o: g for o, g in self._arquivo.ler().items() if g.get("resultado") == "falhou"}
