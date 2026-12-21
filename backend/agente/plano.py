"""A IA monta o plano do dia do time: quantas vagas dar a cada tipo de problema, em que ordem e por quê.

Ela testa distribuições (`simular_plano`), lê o que cada uma recupera e registra a sua (`registrar_plano`).
As contas são de `services.plano`: o código garante a reserva dos atrasos longos e um piso de valor. Vão
para o modelo só totais por tipo de problema, nunca um pedido.
"""

import hashlib
from collections.abc import Mapping, Sequence

from agente.consultas import O_QUE_E
from agente.laco import Conversar, RespostaInvalida
from agente.provedores import ChamadaInvalida, FalhaDoModelo
from agente.validacao import ler_argumentos
from services import plano
from services.fila import Excecao
from services.premissas import CAPACIDADE_DIA, PISO_DO_PLANO, RESERVA_ATRASO_ACIMA_DE
from utils.formato import reais

VERSAO = 1  # suba a cada mudança nas instruções ou na conferência
MAXIMO_DE_CHAMADAS = 6
TEMPO_LIMITE = 60.0

INSTRUCOES = f"""Você é o agente de operações de um grupo de e-commerce. Monte o plano do dia do time: reparta as \
vagas livres entre os tipos de problema e diga em que ordem atacar. Você decide a prioridade.

Como trabalhar
1. Leia os grupos. Cada um traz quantos casos dependem de uma pessoa, o valor que se espera recuperar, o que rendem \
os primeiros casos, quantos clientes ainda esperam a entrega e a causa que se repete.
2. Teste ao menos uma distribuição com simular_plano e compare com a ordem padrão. Ajuste e teste de novo se quiser.
3. Termine com registrar_plano, na ordem em que o time deve atacar.

O que pesar
- O valor recuperável de cada vaga: os primeiros casos de um grupo rendem mais que os últimos.
- Quem espera: num pedido atrasado e não entregue, a chance de o cliente cancelar cresce com os dias.
- O esforço: casos simples liberam o time mais cedo.
- A causa: casos com a mesma origem se resolvem juntos, com o mesmo cuidado.
- A ordem padrão olha caso a caso, pelo esforço e pelo valor, e não vê o conjunto nem quem espera. Divirja dela \
quando houver um motivo que valha o que se deixa de recuperar; se não houver, siga-a.

Limites do sistema
- Os atrasos longos já têm vaga reservada, fora da sua conta.
- As vagas precisam somar exatamente as livres. Um grupo pode ficar de fora.
- O plano precisa recuperar ao menos {PISO_DO_PLANO:.0%} do que a ordem padrão recupera.

Como escrever
- Português do Brasil, frases curtas. Não escreva números, que o sistema mostra, nem códigos com sublinhado.
- motivo: por que esse grupo entra nesse lugar.
- resumo: a ideia do plano em uma ou duas frases."""

_TEXTO = {"type": "string"}
REGISTRAR = {"type": "function", "function": {"name": "registrar_plano"}}
SIMULAR = {"type": "function", "function": {"name": "simular_plano"}}


def _ferramentas(nomes: list[str]) -> list[dict]:
    def objeto(campos: dict) -> dict:
        return {"type": "object", "properties": campos, "required": list(campos), "additionalProperties": False}

    def frentes(**campos: dict) -> dict:
        grupo = {"type": "string", "enum": nomes}
        return {"type": "array", "items": objeto({"grupo": grupo, "vagas": {"type": "integer"}, **campos})}

    def ferramenta(nome: str, descricao: str, campos: dict) -> dict:
        return {"type": "function", "function": {
            "name": nome, "description": descricao, "parameters": objeto(campos),
        }}

    return [
        ferramenta(
            "simular_plano", "Mede uma distribuição das vagas e a compara com a ordem padrão. Não registra.",
            {"frentes": frentes()},
        ),
        ferramenta(
            "registrar_plano", "Registra o plano do dia, na ordem de ataque, e encerra.",
            {"frentes": frentes(motivo=_TEXTO), "resumo": _TEXTO},
        ),
    ]


def abertura(fila: Sequence[Excecao], causas: Sequence[Mapping] = ()) -> str:
    """Tudo o que o modelo sabe antes de simular."""
    linhas = [
        f"O time trata {CAPACIDADE_DIA} casos por dia. Vagas livres para o seu plano: {plano.vagas_livres(fila)}.",
        "Grupos, do maior valor recuperável para o menor:",
    ]
    for g in plano.grupos(fila, causas):
        partes = [f"{g['casos']} casos, {reais(g['recuperavel'])} recuperáveis, {reais(g['em_risco'])} em risco"]
        if g["primeiros"]:
            partes.append("rendem " + ", ".join(f"os {n} primeiros {reais(v)}" for n, v in g["primeiros"].items()))
        partes.append(
            f"{g['sem_entrega']} sem entrega, {g['atraso_longo']} com mais de {RESERVA_ATRASO_ACIMA_DE} dias úteis de atraso"
        )
        if g["simples"] or g["complexos"]:  # sem análise, o esforço ainda não foi avaliado
            partes.append(f"{g['simples']} simples e {g['complexos']} complexos")
        partes.append(f"{g['vagas_no_padrao']} vagas na ordem padrão")
        partes += [f"causa que se repete: {c['causa']}, em {c['casos']} casos" for c in g["causas"]]
        linhas.append(f"- {g['grupo']}: {O_QUE_E[g['grupo']]} {'; '.join(partes)}.")
    return "\n".join(linhas)


def assinatura(texto_da_abertura: str) -> str:
    """Muda quando muda algo que o modelo lê."""
    return hashlib.sha256(texto_da_abertura.encode()).hexdigest()[:16]


def montar(fila: Sequence[Excecao], conversar: Conversar, causas: Sequence[Mapping] = ()) -> dict:
    """Devolve `frentes`, `resumo` e quantas distribuições a IA testou. Só o que passou na conferência."""
    inicio = abertura(fila, causas)
    ferramentas = _ferramentas([g["grupo"] for g in plano.grupos(fila)])
    # A conversa não acumula: cada passo leva um resumo, para caber no limite de tokens por minuto.
    testes: list[str] = []
    problemas: list[str] = []
    for chamada_atual in range(1, MAXIMO_DE_CHAMADAS + 1):
        # Nas duas últimas só resta registrar, com folga para uma correção.
        no_fim = chamada_atual >= MAXIMO_DE_CHAMADAS - 1
        escolha = REGISTRAR if no_fim else "required" if testes else SIMULAR
        mensagens = [
            {"role": "system", "content": INSTRUCOES},
            {"role": "user", "content": _situacao(inicio, testes, problemas)},
        ]
        problemas = []
        try:
            resposta = conversar(mensagens, ferramentas, escolha, TEMPO_LIMITE)
            chamadas = resposta["choices"][0]["message"].get("tool_calls") or []
        except ChamadaInvalida:
            chamadas = []
        except (KeyError, IndexError, TypeError, AttributeError):
            raise FalhaDoModelo from None
        for chamada in chamadas:
            argumentos = ler_argumentos(chamada["function"].get("arguments")) or {}
            frentes = argumentos.get("frentes")
            if chamada["function"]["name"] == "registrar_plano":
                erros = plano.conferir(fila, frentes, argumentos.get("resumo"))
                if not erros:
                    return {
                        "frentes": [{campo: f[campo] for campo in ("grupo", "vagas", "motivo")} for f in frentes],
                        "resumo": argumentos["resumo"],
                        "simulacoes": len(testes),
                    }
            else:
                erros = plano.conferir_vagas(fila, frentes)
                if not erros:
                    testes.append(_descrever_teste(frentes, plano.medir(fila, frentes)))
            problemas += erros
    raise RespostaInvalida("; ".join(problemas) or "o modelo não chamou a ferramenta")


def _descrever_teste(frentes: list[dict], medida: dict) -> str:
    def dia(m: dict) -> str:
        return f"{reais(m['recuperavel'])} recuperáveis, {reais(m['em_risco'])} em risco, {m['sem_entrega']} sem entrega"

    distribuicao = ", ".join(f"{f['grupo']} {f['vagas']}" for f in frentes)
    aviso = "" if plano.rende_o_minimo(medida) else " Abaixo do piso: não pode ser registrado."
    return f"{distribuicao} -> {dia(medida['plano'])}. Ordem padrão: {dia(medida['padrao'])}.{aviso}"


def _situacao(inicio: str, testes: list[str], problemas: list[str]) -> str:
    linhas = [inicio]
    if testes:
        linhas.append("Já simulado, com o dia inteiro do time, reserva incluída:")
        linhas += [f"- {teste}" for teste in testes]
        linhas.append("Simule outra distribuição ou registre o plano.")
    if problemas:
        linhas.append("A última chamada foi recusada. Corrija: " + "; ".join(problemas))
    return "\n".join(linhas)
