"""As ferramentas que o modelo pode chamar, no formato da API."""

from agente.consultas import CONSULTAS
from agente.validacao import CONFIANCAS, DESTINATARIOS


def montar_ferramentas(acoes: list[str]) -> list[dict]:
    """O modelo só consegue registrar uma das ações possíveis para o pedido."""
    return [CONSULTAR_DADOS, _registrar_decisao(acoes)]


CONSULTAR_DADOS = {
    "type": "function",
    "function": {
        "name": "consultar_dados",
        "description": "Faz uma ou mais consultas sobre o pedido. "
        + " ".join(f"{nome}: {descricao}." for nome, (descricao, _) in CONSULTAS.items()),
        "parameters": {
            "type": "object",
            "properties": {"consultas": {"type": "array", "items": {"type": "string", "enum": list(CONSULTAS)}}},
            "required": ["consultas"],
            "additionalProperties": False,
        },
    },
}


def _registrar_decisao(acoes: list[str]) -> dict:
    return {
        "type": "function",
        "function": {
            "name": "registrar_decisao",
            "description": "Registra a decisão final e encerra a investigação.",
            "parameters": {
                "type": "object",
                "properties": {
                    "diagnostico": {"type": "string"},
                    "evidencias": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "De 2 a 5 fatos consultados que sustentam a decisão",
                    },
                    "decisao": {"type": "string", "enum": acoes},
                    "justificativa": {"type": "string"},
                    "confianca": {"type": "string", "enum": list(CONFIANCAS)},
                    "mensagem": {
                        "type": "object",
                        "properties": {
                            "destinatario": {"type": "string", "enum": list(DESTINATARIOS)},
                            "assunto": {"type": "string"},
                            "texto": {"type": "string"},
                        },
                        "required": ["destinatario", "assunto", "texto"],
                        "additionalProperties": False,
                    },
                },
                "required": ["diagnostico", "evidencias", "decisao", "justificativa", "confianca", "mensagem"],
                "additionalProperties": False,
            },
        },
    }


SO_REGISTRAR = {"type": "function", "function": {"name": "registrar_decisao"}}
