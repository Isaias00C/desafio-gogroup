"""O pedido ao modelo para reescrever o briefing, com a resposta conferida pelo código."""

import json

from agente.laco import Conversar
from agente.provedores import ChamadaInvalida
from agente.validacao import ler_argumentos
from services import briefing

INSTRUCOES = """Você redige o briefing diário de uma operação de e-commerce, para a gestão e para o operador. \
Reescreva cada resposta para ficar mais clara e direta, em português do Brasil, com frases curtas.

- Não mude o sentido e não troque o que cada número mede.
- Copie todos os números exatamente como estão, em algarismos. Não some, não arredonde, não crie outros.
- Não acrescente fatos, causas, conselhos nem elogios.
- Onde o texto diz que algo é simulado, continue dizendo.
- Devolva as respostas na mesma ordem, com registrar_briefing."""

LISTA = {"type": "array", "items": {"type": "string"}}
FERRAMENTA = {
    "type": "function",
    "function": {
        "name": "registrar_briefing",
        "description": "Registra as respostas reescritas.",
        "parameters": {
            "type": "object",
            "properties": {parte: LISTA for parte in briefing.PARTES},
            "required": list(briefing.PARTES),
            "additionalProperties": False,
        },
    },
}
REGISTRAR = {"type": "function", "function": {"name": "registrar_briefing"}}
TENTATIVAS = 3


def redigir(conversar: Conversar, base: dict) -> dict | None:
    textos = {parte: base[parte] for parte in briefing.PARTES}
    mensagens = [
        {"role": "system", "content": INSTRUCOES},
        {"role": "user", "content": json.dumps(textos, ensure_ascii=False)},
    ]
    for _ in range(TENTATIVAS):
        try:
            resposta = conversar(mensagens, [FERRAMENTA], REGISTRAR, 60)
            argumentos = resposta["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"]
        except (ChamadaInvalida, KeyError, IndexError, TypeError):
            continue
        redigido = ler_argumentos(argumentos) or {}
        erros = briefing.conferir_redacao(base, redigido)
        if not erros:
            return redigido
        print("Recusado:", "; ".join(erros))
        mensagens.append({"role": "user", "content": "Recusado. Corrija: " + "; ".join(erros)})
    return None
