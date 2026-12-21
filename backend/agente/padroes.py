"""A IA descobre as maiores causas das exceções, em vários passos. É o que a aba Causas mostra.

Ela escolhe o que cruzar (`cruzar`), lê as contagens e o valor em risco de cada grupo e registra até cinco
causas (`registrar_padroes`). Os números saem sempre de `services.padroes`: o modelo aponta o recorte, o
código mede e recusa o que não se concentra. Vão para o modelo só totais, nunca um pedido.
"""

from collections.abc import Mapping, Sequence

from agente.consultas import O_QUE_E
from agente.laco import Conversar, RespostaInvalida
from agente.provedores import ChamadaInvalida, FalhaDoModelo
from agente.validacao import ler_argumentos
from services import padroes
from services.pedidos import Pedido
from utils.formato import reais

VERSAO = 3  # 3: as cinco maiores causas, na ordem do agente
MAXIMO_DE_CHAMADAS = 10
TEMPO_LIMITE = 60.0

INSTRUCOES = f"""Você é o agente de operações de um grupo de e-commerce. Descubra quais são as \
{padroes.MAXIMO_DE_PADROES} maiores causas dos pedidos com problema: máquina, turno, centro de distribuição, \
transportadora, região, produto, lote, marca.

Como trabalhar
1. Veja onde está o valor em risco: as maiores causas pesam no total das exceções, não só dentro de um \
tipo pequeno.
2. Chame cruzar para os tipos de problema com mais valor em risco. Peça vários cruzamentos de uma vez.
3. Quando um grupo se destacar, cruze com uma segunda dimensão para ver se a causa fica mais precisa.
4. Termine com registrar_padroes: até {padroes.MAXIMO_DE_PADROES} causas, na ordem em \
que a operação deve atacá-las: a primeira é a principal. O valor em risco pesa mais, mas você decide.

O que é uma causa
- Um recorte que se concentra: pelo menos {padroes.MINIMO_DE_CASOS} casos, {padroes.PARTE_MINIMA:.0f}% dos \
casos do tipo e uma parte {padroes.RAZAO_MINIMA:.1f} vez maior que a do mesmo grupo nos outros pedidos com \
problema.
- Prefira o recorte mais simples que explica os casos. Só acrescente uma dimensão se ela concentrar bem mais.
- Uma causa por origem: dois recortes não podem repetir os mesmos pedidos.
- Se um tipo grande não tem recorte que se concentre, deixe-o de fora: o sistema o soma ao que sobra.

Como escrever
- Português do Brasil, frases curtas. Não escreva números: o sistema mostra as contagens.
- explicacao: o que provavelmente está acontecendo, como hipótese.
- acao: o que mudar no processo.
- responsavel: a área que cuida disso."""

_TEXTO = {"type": "string"}


def _ferramenta(nome: str, descricao: str, campos: dict) -> dict:
    return {"type": "function", "function": {"name": nome, "description": descricao, "parameters": {
        "type": "object", "properties": campos, "required": list(campos), "additionalProperties": False,
    }}}


def _objeto(campos: dict) -> dict:
    return {"type": "object", "properties": campos, "required": list(campos), "additionalProperties": False}


def montar_ferramentas(tipos: Sequence[str]) -> list[dict]:
    tipo = {"type": "string", "enum": list(tipos)}
    dimensao = {"type": "string", "enum": list(padroes.DIMENSOES)}
    filtro = _objeto({"dimensao": dimensao, "valor": _TEXTO})
    return [
        _ferramenta("cruzar", "Conta os casos de um tipo de problema por uma ou duas dimensões.", {
            "cruzamentos": {"type": "array", "items": _objeto({
                "tipo": tipo, "dimensoes": {"type": "array", "items": dimensao},
            })},
        }),
        _ferramenta("registrar_padroes", "Registra as maiores causas encontradas, da principal para a menor, e encerra.", {
            "padroes": {"type": "array", "items": _objeto({
                "tipo": tipo, "filtros": {"type": "array", "items": filtro},
                "explicacao": _TEXTO, "acao": _TEXTO, "responsavel": _TEXTO,
            })},
        }),
    ]


REGISTRAR = {"type": "function", "function": {"name": "registrar_padroes"}}


def investigar(pedidos: Sequence[Pedido], conversar: Conversar, riscos: Mapping[str, float] | None = None) -> dict:
    """Devolve `padroes`, só os que o código confirmou, e `consultas`, quantos cruzamentos o agente pediu.

    `riscos` é o valor em risco de cada pedido, por número. Só os totais por tipo e por grupo vão para o modelo.
    """
    totais = padroes.totais_por_tipo(pedidos)
    em_risco = padroes.riscos_por_tipo(pedidos, riscos) if riscos is not None else {}
    ferramentas = montar_ferramentas(list(totais))
    abertura = "Casos por tipo de problema:\n" + "\n".join(
        f"- {tipo}: {total} casos{_em_risco(em_risco.get(tipo))}. {O_QUE_E[tipo]}"
        for tipo, total in sorted(totais.items(), key=lambda par: -em_risco.get(par[0], 0.0))  # maior valor primeiro
    )
    # A conversa não acumula: cada passo leva um resumo, para caber no limite de tokens por minuto.
    cruzados: dict[str, str] = {}
    problemas: list[str] = []
    consultas, corrigiu = 0, False
    for chamada_atual in range(1, MAXIMO_DE_CHAMADAS + 1):
        # Nas duas últimas só resta registrar, com folga para uma correção.
        escolha = REGISTRAR if consultas and chamada_atual >= MAXIMO_DE_CHAMADAS - 1 else "required"
        mensagens = [
            {"role": "system", "content": INSTRUCOES},
            {"role": "user", "content": _situacao(abertura, cruzados, problemas)},
        ]
        try:
            mensagem = conversar(mensagens, ferramentas, escolha, TEMPO_LIMITE)["choices"][0]["message"]
            chamadas = mensagem.get("tool_calls") or []
        except ChamadaInvalida:
            chamadas = []
        except (KeyError, IndexError, TypeError, AttributeError):
            raise FalhaDoModelo from None
        for chamada in chamadas:
            funcao = chamada["function"]
            argumentos = ler_argumentos(funcao.get("arguments")) or {}
            if funcao["name"] == "registrar_padroes":
                aceitos, recusas = padroes.conferir(pedidos, argumentos.get("padroes"))
                if consultas and (not recusas or corrigiu):
                    return {"padroes": aceitos, "consultas": consultas}
                corrigiu = corrigiu or bool(recusas)
                problemas = recusas or ["cruze os dados antes de registrar"]
                continue
            lista = argumentos.get("cruzamentos")
            for pedido_de_cruzamento in lista[:8] if isinstance(lista, list) else []:
                resultado = padroes.cruzar(pedidos, pedido_de_cruzamento, riscos)
                if "erro" in resultado:
                    continue
                titulo = f"{resultado['tipo']} por {' e '.join(resultado['dimensoes'])}"
                if titulo not in cruzados:
                    cruzados[titulo] = _resumir(resultado)
                    consultas += 1
    raise RespostaInvalida


def _em_risco(valor: float | None) -> str:
    return "" if valor is None else f", {reais(valor)} em risco"


def _resumir(resultado: dict) -> str:
    """Só os grupos que passam no critério: é o que interessa para registrar ou detalhar."""
    achados = [
        f"{' + '.join(g['grupo'])}: {g['casos']} de {g['total']} ({g['percentual']}%, "
        f"nos outros {g['percentual_nos_outros']}%){_em_risco(g.get('valor_em_risco'))}"
        for g in resultado["grupos"] if g["e_padrao"]
    ]
    return "; ".join(achados) or "nenhum grupo se concentra"


def _situacao(abertura: str, cruzados: dict[str, str], problemas: list[str]) -> str:
    linhas = [abertura]
    if cruzados:
        linhas.append("Já cruzado (não repita):")
        linhas += [f"- {titulo}: {achado}" for titulo, achado in cruzados.items()]
        linhas.append("Cruze o que falta ou, se já basta, registre os padrões.")
    if problemas:
        linhas.append("O registro anterior foi recusado. Registre a lista inteira de novo: " + "; ".join(problemas))
    return "\n".join(linhas)
