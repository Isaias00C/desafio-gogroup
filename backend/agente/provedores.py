"""As chamadas aos modelos, por LangChain: Groq e Anthropic. Nada aqui conhece o negócio.

Entra e sai o formato de chat da OpenAI, que o resto do agente já usa. Os imports do LangChain
ficam dentro das funções: o servidor sobe sem carregá-los e só os usa na análise ao vivo. Quem escolhe
entre os dois provedores é `agente.roteador`.
"""

import json
import logging
import os
import re

PROVEDORES = ("groq", "anthropic")
MODELOS_PADRAO = {"groq": "openai/gpt-oss-120b", "anthropic": "claude-haiku-5-5"}
CHAVES = {"groq": "GROQ_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}
MODELOS = {"groq": "GROQ_MODELO", "anthropic": "ANTHROPIC_MODELO"}
# No Claude, o raciocínio também conta na saída.
MAXIMO_DE_SAIDA = {"groq": 2500, "anthropic": 8000}
MAIOR_ESPERA = 120  # acima disso, o limite que acabou é o do dia
ESPERA_DE_SOBRECARGA = 10
_POR_MINUTO = re.compile(r"per minute|\((?:TPM|RPM)\)", re.IGNORECASE)
_POR_DIA = re.compile(r"per day|\((?:TPD|RPD)\)", re.IGNORECASE)

registro = logging.getLogger(__name__)


class SemChave(Exception):
    """A chave do provedor não está configurada."""


class LimiteAtingido(Exception):
    """O provedor respondeu 429. `diario` quer dizer que esperar um pouco não resolve."""

    def __init__(self, esperar_segundos: int | None, diario: bool = False):
        super().__init__("Limite do provedor atingido")
        self.esperar_segundos = esperar_segundos
        self.diario = diario


class FalhaDoModelo(Exception):
    """Rede, tempo esgotado, chave recusada ou erro do serviço."""


class ChamadaInvalida(Exception):
    """O modelo gerou uma chamada de ferramenta que o provedor recusou."""


def modelo_do(provedor: str) -> str:
    return os.environ.get(MODELOS[provedor]) or MODELOS_PADRAO[provedor]


def tem_chave(provedor: str) -> bool:
    return bool(os.environ.get(CHAVES[provedor]))


def estimar_tokens(mensagens: list[dict], ferramentas: list[dict]) -> int:
    """Só a entrada, a uns 4 caracteres por token."""
    return len(json.dumps([mensagens, ferramentas], ensure_ascii=False)) // 4


def conversar_groq(
    mensagens: list[dict],
    ferramentas: list[dict],
    escolha: str | dict,
    tempo_limite: float,
    esforco: str = "medium",
) -> dict:
    chave = _chave("groq")
    import groq
    from langchain_groq import ChatGroq

    modelo = ChatGroq(
        model=modelo_do("groq"),
        api_key=chave,
        temperature=0.3,
        reasoning_effort=esforco,
        model_kwargs={"max_completion_tokens": MAXIMO_DE_SAIDA["groq"]},
        timeout=tempo_limite,
        max_retries=0,  # quem espera e troca de provedor é o nosso código
    )
    try:
        resposta = modelo.bind_tools(ferramentas, tool_choice=escolha).invoke(_para_langchain(mensagens))
    except (groq.GroqError, OSError, ValueError) as erro:
        raise _traduzir(erro, "groq") from None
    return _para_o_agente(resposta, "groq")


def conversar_anthropic(
    mensagens: list[dict],
    ferramentas: list[dict],
    escolha: str | dict,
    tempo_limite: float,
    esforco: str = "medium",
) -> dict:
    """Sem temperature, top_p, top_k nem budget_tokens, que o modelo recusa.

    O raciocínio fica ligado, e com ele não dá para obrigar a chamada: vai `tool_choice` auto,
    o pedido vai escrito na conversa e quem chama confere se a ferramenta veio. `strict` garante que a
    chamada traga todos os campos: sem ele, o modelo às vezes escreve um campo dentro do texto do anterior.
    """
    chave = _chave("anthropic")
    import anthropic
    from langchain_anthropic import ChatAnthropic

    modelo = ChatAnthropic(
        model=modelo_do("anthropic"),
        api_key=chave,
        effort=esforco,
        max_tokens=MAXIMO_DE_SAIDA["anthropic"],
        timeout=tempo_limite,
        max_retries=0,
    )
    conversa = _para_langchain(pedir_a_ferramenta(mensagens, ferramentas, escolha), com_blocos=True)
    # O LangChain ignora o `strict` do bind_tools se a ferramenta, que já vem neste formato, não o trouxer.
    estritas = [{**f, "function": {**f["function"], "strict": True}} for f in ferramentas]
    try:
        resposta = modelo.bind_tools(estritas, tool_choice="auto", strict=True).invoke(conversa)
    except (anthropic.AnthropicError, OSError, ValueError) as erro:
        raise _traduzir(erro, "anthropic") from None
    pronta = _para_o_agente(resposta, "anthropic")
    chamadas, ordem = pronta["choices"][0]["message"]["tool_calls"], _ordem(ferramentas, escolha)
    if chamadas and ordem:
        chamadas[0]["ordem_anthropic"] = ordem
    return pronta


def pedir_a_ferramenta(mensagens: list[dict], ferramentas: list[dict], escolha: str | dict) -> list[dict]:
    """O pedido que substitui o `tool_choice` obrigatório, sem mexer no que já foi enviado.

    O Claude recusa (400) o raciocínio devolvido se algo antes dele mudou. Por isso a mensagem de sistema é a
    mesma em toda a conversa, a ordem de usar uma ferramenta específica vai no fim, e a ordem de cada chamada
    anterior volta ao lugar em que estava.
    """
    nomes = [f["function"]["name"] for f in ferramentas]
    pedido = f"a ferramenta {nomes[0]}" if len(nomes) == 1 else f"uma das ferramentas: {', '.join(nomes)}"
    instrucao = f"Responda sempre chamando {pedido}. Não responda só com texto."
    if mensagens and mensagens[0]["role"] == "system":
        conversa = [{**mensagens[0], "content": f"{mensagens[0]['content']}\n\n{instrucao}"}]
        restantes = mensagens[1:]
    else:
        conversa, restantes = [{"role": "system", "content": instrucao}], mensagens
    for m in restantes:
        chamadas = m.get("tool_calls") or []
        ordem = chamadas[0].get("ordem_anthropic") if chamadas else None
        if ordem:
            conversa.append({"role": "user", "content": ordem})
        conversa.append(m)
    ordem = _ordem(ferramentas, escolha)
    return [*conversa, {"role": "user", "content": ordem}] if ordem else conversa


def _ordem(ferramentas: list[dict], escolha: str | dict) -> str | None:
    """Só quando há mais de uma ferramenta e o agente quer uma delas."""
    if not isinstance(escolha, dict) or len(ferramentas) < 2:
        return None
    return f"Agora chame a ferramenta {escolha['function']['name']}."


def _chave(provedor: str) -> str:
    chave = os.environ.get(CHAVES[provedor])
    if not chave:
        raise SemChave(f"{CHAVES[provedor]} não está configurada")
    return chave


def _argumentos(texto: object) -> dict:
    try:
        dados = json.loads(texto) if isinstance(texto, str) else texto
    except ValueError:
        return {}
    return dados if isinstance(dados, dict) else {}


def _para_langchain(mensagens: list[dict], com_blocos: bool = False) -> list:
    """`com_blocos` devolve ao Claude os blocos da resposta dele, com o raciocínio."""
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

    conversa = []
    for m in mensagens:
        if m["role"] == "system":
            conversa.append(SystemMessage(m["content"]))
        elif m["role"] == "user":
            conversa.append(HumanMessage(m["content"]))
        elif m["role"] == "tool":
            conversa.append(ToolMessage(m["content"], tool_call_id=m["tool_call_id"], name=m.get("name")))
        else:
            chamadas = m.get("tool_calls") or []
            blocos = chamadas[0].get("blocos_anthropic") if com_blocos and chamadas else None
            conversa.append(AIMessage(
                content=blocos or m.get("content") or "",
                tool_calls=[
                    {
                        "name": c["function"]["name"],
                        "args": _argumentos(c["function"].get("arguments")),
                        "id": c["id"],
                        "type": "tool_call",
                    }
                    for c in chamadas
                ],
            ))
    return conversa


def _chamada(identificador: str, nome: str, argumentos: str) -> dict:
    return {"id": identificador, "type": "function", "function": {"name": nome, "arguments": argumentos}}


def _para_o_agente(resposta, provedor: str) -> dict:
    """A resposta do LangChain no formato de chat da OpenAI, com o provedor e o uso."""
    chamadas = [
        _chamada(c["id"], c["name"], json.dumps(c["args"], ensure_ascii=False)) for c in resposta.tool_calls
    ]
    # Argumentos que não são JSON seguem como vieram, para a conferência recusar.
    chamadas += [_chamada(c["id"], c["name"], c["args"] or "") for c in resposta.invalid_tool_calls]
    texto = resposta.content
    if isinstance(texto, list):
        if chamadas and provedor == "anthropic":
            chamadas[0]["blocos_anthropic"] = texto
        texto = "".join(b.get("text", "") for b in texto if isinstance(b, dict) and b.get("type") == "text")
    uso = resposta.usage_metadata or {}
    entrada, saida = uso.get("input_tokens", 0), uso.get("output_tokens", 0)
    return {
        "choices": [{"message": {"role": "assistant", "content": texto, "tool_calls": chamadas}}],
        "usage": {"prompt_tokens": entrada, "completion_tokens": saida, "total_tokens": entrada + saida},
        "provedor": provedor,
        "modelo": modelo_do(provedor),
    }


def _traduzir(erro: Exception, provedor: str) -> Exception:
    status = getattr(erro, "status_code", None)
    cabecalhos = getattr(getattr(erro, "response", None), "headers", None) or {}
    espera = _segundos(cabecalhos.get("retry-after"))
    if status == 429:
        return LimiteAtingido(espera, _e_do_dia(str(erro), cabecalhos, espera, provedor))
    if status == 529:  # serviço sobrecarregado
        return LimiteAtingido(espera or ESPERA_DE_SOBRECARGA)
    codigo = _codigo_do_erro(erro)
    # Só o código: a mensagem do serviço não vai para o log nem para a tela.
    registro.warning("%s respondeu %s (%s)", provedor, status or type(erro).__name__, codigo)
    if status == 400 and codigo in ("tool_use_failed", "json_validate_failed"):
        return ChamadaInvalida()
    return FalhaDoModelo()


def _e_do_dia(mensagem: str, cabecalhos, espera: int | None, provedor: str) -> bool:
    if _POR_MINUTO.search(mensagem):
        return False
    if _POR_DIA.search(mensagem):
        return True
    # No Groq, o cabeçalho de chamadas restantes é sempre o do dia.
    if provedor == "groq" and cabecalhos.get("x-ratelimit-remaining-requests") == "0":
        return True
    return espera is not None and espera > MAIOR_ESPERA


def _codigo_do_erro(erro: Exception) -> str:
    corpo = getattr(erro, "body", None)
    if not isinstance(corpo, dict):
        return "sem código"
    dentro = corpo.get("error")
    dentro = dentro if isinstance(dentro, dict) else corpo
    return str(dentro.get("code") or dentro.get("type") or "sem código")


def _segundos(cabecalho: str | None) -> int | None:
    try:
        return max(1, int(float(cabecalho or "") + 0.999))
    except ValueError:
        return None
