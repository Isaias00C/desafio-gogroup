"""A IA escreve a política da operação: uma diretriz por grupo de casos, que o código aplica à fila inteira.

Uma conversa por tipo de problema. Ela lê os totais de cada grupo e a causa que ela mesma descobriu, testa
diretrizes (`simular_politica`) e registra as suas (`registrar_politica`). As contas são de `services.politica`.
Vão para o modelo só totais, nunca um pedido, e nem a escolha da regra nem os alertas escritos à mão no código:
senão ela só os repetiria.
"""

import hashlib
from collections import Counter
from collections.abc import Mapping, Sequence

from agente.analise import DESTINATARIO, fatos
from agente.consultas import EFEITO_DA_ACAO, O_QUE_E, orientar_mensagem
from agente.laco import Conversar
from agente.provedores import ChamadaInvalida, FalhaDoModelo
from agente.validacao import ler_argumentos
from services import padroes, politica
from services.decisao import REQUER_APROVACAO
from services.fila import Excecao
from services.pedidos import Rotas
from services.premissas import CHANCES_DE_REPETIR, PADRAO
from services.risco import TIPOS_DE_UM_ITEM
from services.esforco import NIVEIS
from utils import rotulos
from utils.formato import reais

VERSAO = 1  # suba a cada mudança nas instruções, nos grupos ou na conferência
MAXIMO_DE_CHAMADAS = 6  # por tipo de problema
TEMPO_LIMITE = 120.0
FAIXAS_DE_REEMBOLSO = (0, 20, 30, 40, 60)

INSTRUCOES = f"""Você comanda a operação de pedidos com problema de um grupo de e-commerce brasileiro. Escreva a \
política: para cada grupo de casos, o que fazer, com que cuidado, quem faz e o e-mail que executa. O sistema aplica a \
sua política a todos os pedidos do grupo. Não existe outra regra: grupo sem diretriz fica parado.

Como trabalhar
1. Leia os grupos. Cada um traz os totais, a causa que a sua investigação apontou, se houver, e quanto cada ação \
recupera conforme a chance de o problema se repetir.
2. Teste com simular_politica e compare, com e sem os cuidados que fizerem sentido. Teste de novo se quiser.
3. Termine com registrar_politica, com uma diretriz para cada grupo.

Como decidir
- O reenvio que repete o erro é dinheiro perdido: o cliente continua sem o produto. Pergunte o que, no caminho do \
pedido, causou o problema, e o que precisa ser diferente desta vez. Ninguém sabe a chance exata de repetir: prefira o \
que vai bem em todas as chances mostradas.
- cuidados: até {politica.MAXIMO_DE_CUIDADOS}, só os que atacam a causa do grupo. Cuidado dá trabalho a quem executa: \
sem causa que o justifique, deixe a lista vazia.
- acao: a do grupo. reembolsar_ate: nos pedidos em que o reembolso custa até este valor, o sistema reembolsa em vez de \
fazer a ação do grupo. Use 0 para nunca trocar.
- quem: agente, se a diretriz resolve o grupo sem uma pessoa olhar caso a caso; pessoa, se cada caso precisa de um \
julgamento que uma diretriz não dá. O time só trata poucos casos por dia, então pessoa é a exceção. Os limites de \
dinheiro são do sistema: valor alto não é motivo.
- confianca: alta, media ou baixa, na sua diretriz para o grupo. Com baixa, o grupo inteiro vai para uma pessoa.
- complexidade: o trabalho que um caso do grupo daria a uma pessoa: {', '.join(NIVEIS)}.
- motivo: até duas frases em português simples, com o que levou à decisão. Sem números nem nomes internos com \
sublinhado. Aparece ao lado de cada pedido do grupo.

E-mails
- Um para cada ação usada no grupo, contando reembolsar quando reembolsar_ate passa de zero. Encerrar alarme falso não \
tem e-mail.
- É um modelo: o sistema troca as lacunas pelos dados de cada pedido. Lacunas que existem: \
{', '.join('{' + n + '}' for n in politica.LACUNAS)}. {{substituta}} é a transportadora nova, para o cuidado \
outra_transportadora; {{quantidade}} é só o número de itens do pedido inteiro, nunca o nome do que faltou. Cite sempre \
{{pedido}}.
- O texto precisa ser verdade para todos os pedidos do grupo. Não escreva número, valor, data, prazo, link, telefone \
nem nome de pessoa.
- Português do Brasil, frases curtas. Siga a orientação da ação.
- Ao cliente: comece com "Olá", sem nome, e assine "Equipe {{marca}}". Não dê prazo nem ofereça nada além da ação. Não \
cite custo, causa interna, transportadora, centro de distribuição, lote nem impressora.
- À transportadora: comece com "Olá", sem dizer o nome de ninguém.
- À transportadora e ao cd: assine "Equipe de Operações". Quem executa só sabe do cuidado se ele estiver escrito."""

_TEXTO = {"type": "string"}
SIMULAR = {"type": "function", "function": {"name": "simular_politica"}}
REGISTRAR = {"type": "function", "function": {"name": "registrar_politica"}}


def _objeto(campos: dict) -> dict:
    return {"type": "object", "properties": campos, "required": list(campos), "additionalProperties": False}


def _ferramentas(nomes: list[str], acoes: list[str]) -> list[dict]:
    cuidados = [c for c, dados in politica.CUIDADOS.items() if dados.acoes & set(acoes)]
    item = {"type": "string", "enum": cuidados} if cuidados else {"type": "string", "enum": ["nenhum"]}
    escolhas = {
        "grupo": {"type": "string", "enum": nomes},
        "acao": {"type": "string", "enum": acoes},
        "reembolsar_ate": {"type": "number"},
        "cuidados": {"type": "array", "items": item},
    }
    email = _objeto({"acao": {"type": "string", "enum": acoes}, "assunto": _TEXTO, "texto": _TEXTO})
    completa = {
        **escolhas,
        "quem": {"type": "string", "enum": list(politica.QUEM)},
        "confianca": {"type": "string", "enum": ["alta", "media", "baixa"]},
        "complexidade": {"type": "string", "enum": list(NIVEIS)},
        "motivo": _TEXTO,
        "emails": {"type": "array", "items": email},
    }

    def ferramenta(nome: str, descricao: str, campos: dict) -> dict:
        lista = _objeto({"diretrizes": {"type": "array", "items": _objeto(campos)}})
        return {"type": "function", "function": {"name": nome, "description": descricao, "parameters": lista}}

    return [
        ferramenta("simular_politica", "Mede escolhas, sem registrar.", escolhas),
        ferramenta("registrar_politica", "Registra a diretriz de cada grupo e encerra.", completa),
    ]


def _recupera(
    casos: Sequence[Excecao], diretriz: Mapping, base: Mapping, grupo: str, chance: float
) -> float:
    """Pela causa que a IA descobriu: o problema pode se repetir, a não ser que um cuidado mexa nela."""
    provisoria = {**base, "diretrizes": {grupo: diretriz}}
    total = 0.0
    for e in casos:
        ajustada, acao, cuidados, _ = politica.preparar(e, provisoria)
        custo = next(o.custo for o in ajustada.opcoes if o.acao == acao)
        repete = chance if acao in politica.REENVIOS and _sem_defesa(e, cuidados, base["causas"]) else 0.0
        total += PADRAO.eficacia(acao) * (1 - repete) * e.risco.total - custo
    return round(total, 2)


def _sem_defesa(e: Excecao, cuidados: Sequence[str], causas: Sequence[Mapping]) -> bool:
    causa = politica.causa_do_pedido(e.pedido, causas)
    return causa is not None and not any(politica.CUIDADOS[c].dimensoes & set(causa["filtros"]) for c in cuidados)


def _nas_chances(casos: Sequence[Excecao], diretriz: Mapping, base: Mapping, grupo: str) -> str:
    """O recuperável em cada chance de repetir; um valor só quando a chance não muda nada."""
    valores = _medir(casos, diretriz, base, grupo)
    if len(set(valores)) == 1:
        return reais(valores[0])
    return ", ".join(f"{reais(v)} se {c:.0%} se repetirem" for c, v in zip(CHANCES_DE_REPETIR, valores, strict=True))


def _medir(casos: Sequence[Excecao], diretriz: Mapping, base: Mapping, grupo: str) -> tuple[float, ...]:
    return tuple(_recupera(casos, diretriz, base, grupo, c) for c in CHANCES_DE_REPETIR)


def _melhor_que_ela_testou(valores: tuple[float, ...], testadas: Mapping[str, tuple[float, ...]]) -> str | None:
    """Uma escolha que a própria IA simulou e que rende mais em todas as chances, por mais que centavos."""
    melhores = {
        nome: outros for nome, outros in testadas.items()
        if all(o > v + max(1.0, 0.01 * abs(v)) for o, v in zip(outros, valores, strict=True))
    }
    return max(melhores, key=lambda nome: sum(melhores[nome]), default=None)


def _escolha(acao: str, ate: float = 0, cuidados: Sequence[str] = ()) -> dict:
    return {"acao": acao, "reembolsar_ate": ate, "cuidados": list(cuidados)}


def _descrever_grupo(nome: str, codigo: str, casos: Sequence[Excecao], base: Mapping) -> str:
    _, situacao, _ = codigo.split("|", 2)
    status = Counter(rotulos.STATUS[e.pedido.status] for e in casos)
    causa = politica.causa_do_pedido(casos[0].pedido, base["causas"])
    linhas = [
        f"{nome}: {len(casos)} casos, {politica.SITUACOES[situacao]}. Valor em risco: "
        f"{reais(sum(e.risco.total for e in casos))}. Status: " + ", ".join(f"{s} {n}" for s, n in status.most_common()) + ".",
        f"  Causa que a sua investigação apontou: {_causa(causa)}" if causa else "  Sem causa apontada na investigação.",
    ]
    acoes = [o.acao for o in casos[0].opcoes]
    for acao in acoes:
        linhas.append(f"  {acao}: recupera {_nas_chances(casos, _escolha(acao), base, codigo)}")
    if "reembolsar" in acoes and len(acoes) > 1:
        outra = next(a for a in acoes if a != "reembolsar")
        custos = [next(o.custo for o in e.opcoes if o.acao == "reembolsar") for e in casos]
        partes = [
            f"até {reais(ate)} ({sum(c <= ate for c in custos)} casos) {reais(_recupera(casos, _escolha(outra, ate), base, codigo, 0.0))}"
            for ate in FAIXAS_DE_REEMBOLSO[1:]
        ]
        linhas.append(f"  {outra} e reembolsar os baratos, sem repetição: " + ", ".join(partes))
    return "\n".join(linhas)


def _causa(causa: Mapping) -> str:
    filtros = " e ".join(f"{padroes.DIMENSOES[d]} {v}" for d, v in causa["filtros"].items())
    return f"{filtros}. {causa['explicacao']}"


def _orientacao(e: Excecao, acao: str) -> str:
    destino = DESTINATARIO.get(acao)
    if destino is None:
        return "Não há e-mail."
    if destino == "cd":
        verbo = "produzir de novo e enviar" if acao == "refazer_personalizacao" else "enviar de novo"
        o_que = "o item que falta" if e.pedido.tipo == "item_faltante" else "o produto do pedido"
        endereco = " Peça para conferir o endereço antes." if e.pedido.tipo == "devolvido_transportadora" else ""
        return (
            f"Ao cd. É a ordem de execução: peça para {verbo} {o_que}, com os cuidados do grupo escritos por extenso, e "
            f"para responder confirmando quando sair.{endereco}"
        )
    if acao == "reembolsar":
        o_que = "o valor do item que teve problema" if e.pedido.tipo in TIPOS_DE_UM_ITEM else "o valor pago no pedido"
        return f"Ao cliente. Peça desculpas e diga que {o_que} será reembolsado, sem escrever o valor."
    return orientar_mensagem(e.pedido, acao)


def abertura(tipo: str, grupos: Mapping[str, Sequence[Excecao]], base: Mapping) -> str:
    """Tudo o que o modelo sabe antes de simular. `grupos` são só os deste tipo de problema."""
    casos = [e for lista in grupos.values() for e in lista]
    acoes = _acoes(casos)
    exemplo = {o.acao: e for e in casos for o in e.opcoes}
    linhas = [f"Problema: {rotulos.TIPOS[tipo]}. {O_QUE_E[tipo]}", "Ações possíveis:"]
    for a in acoes:
        dinheiro = " Gasta dinheiro da empresa." if a in REQUER_APROVACAO else ""
        linhas.append(f"- {a}: {EFEITO_DA_ACAO[a]}{dinheiro} E-mail: {_orientacao(exemplo[a], a)}")
    cuidados = [(c, d) for c, d in politica.CUIDADOS.items() if d.acoes & set(acoes)]
    if cuidados:
        linhas.append("Cuidados possíveis:")
        linhas += [f"- {c}: {d.o_que_e}." for c, d in cuidados]
    linhas.append("Grupos:")
    linhas += [
        _descrever_grupo(nome, codigo, lista, base)
        for nome, (codigo, lista) in zip(nomes_curtos(grupos), grupos.items(), strict=True)
    ]
    return "\n".join(linhas)


def _acoes(casos: Sequence[Excecao]) -> list[str]:
    return sorted({o.acao for e in casos for o in e.opcoes})


def nomes_curtos(grupos: Mapping) -> list[str]:
    return [f"g{n}" for n in range(1, len(grupos) + 1)]


def assinatura(fila: Sequence[Excecao], causas: Sequence[Mapping], rotas: Rotas) -> str:
    """Muda quando muda algo que o modelo lê ou os casos de um grupo."""
    base = nova_base(causas, rotas)
    textos = [abertura(tipo, grupos, base) for tipo, grupos in por_tipo(fila, causas).items()]
    return hashlib.sha256("\n".join([INSTRUCOES, *textos]).encode()).hexdigest()[:16]


def nova_base(causas: Sequence[Mapping], rotas: Rotas) -> dict:
    limpas = [{c: causa[c] for c in ("tipo", "filtros", "explicacao")} for causa in causas]
    return {"causas": limpas, "substitutas": politica.substitutas(rotas, limpas), "diretrizes": {}}


def por_tipo(fila: Sequence[Excecao], causas: Sequence[Mapping]) -> dict[str, dict[str, list[Excecao]]]:
    tipos: dict[str, dict[str, list[Excecao]]] = {}
    for codigo, casos in politica.agrupar(fila, causas).items():
        tipos.setdefault(codigo.split("|", 1)[0], {})[codigo] = casos
    return tipos


def escrever(
    tipo: str, grupos: Mapping[str, Sequence[Excecao]], base: Mapping, conversar: Conversar
) -> tuple[dict[str, dict], dict]:
    """As diretrizes aceitas dos grupos deste tipo e o que aconteceu: simulações, recusas e grupos sem diretriz.

    Cada grupo é aceito por si. O que não passar até a última chamada fica sem diretriz, e os casos aguardam.
    """
    nomes = dict(zip(nomes_curtos(grupos), grupos, strict=True))
    inicio = abertura(tipo, grupos, base)
    ferramentas = _ferramentas(list(nomes), _acoes([e for lista in grupos.values() for e in lista]))
    aceitas: dict[str, dict] = {}
    testes: list[str] = []
    testadas: dict[str, dict[str, tuple[float, ...]]] = {codigo: {} for codigo in grupos}
    questionados: set[str] = set()  # cada grupo é questionado uma vez; se a IA insistir, vale a decisão dela
    problemas: list[str] = []
    recusas: list[str] = []
    for chamada_atual in range(1, MAXIMO_DE_CHAMADAS + 1):
        so_registrar = bool(aceitas or recusas) or chamada_atual >= MAXIMO_DE_CHAMADAS - 2
        escolha = REGISTRAR if so_registrar else "required" if testes else SIMULAR
        # A conversa não acumula: cada passo leva um resumo, para caber no limite por minuto.
        mensagens = [
            {"role": "system", "content": INSTRUCOES},
            {"role": "user", "content": _situacao(inicio, testes, [n for n, c in nomes.items() if c in aceitas], problemas)},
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
            propostas = (ler_argumentos(chamada["function"].get("arguments")) or {}).get("diretrizes")
            if not isinstance(propostas, list):
                problemas.append("diretrizes precisa ser uma lista")
                continue
            registra = chamada["function"]["name"] == "registrar_politica"
            for proposta in propostas:
                codigo = nomes.get(proposta.get("grupo")) if isinstance(proposta, dict) else None
                if codigo is None:
                    problemas.append("uma diretriz veio sem um grupo da lista")
                    continue
                if codigo in aceitas:
                    continue
                diretriz, casos = _montar(proposta), grupos[codigo]
                if registra:
                    erros = politica.conferir(diretriz, casos, base, fatos)
                    if not erros and codigo not in questionados:
                        melhor = _melhor_que_ela_testou(_medir(casos, diretriz, base, codigo), testadas[codigo])
                        if melhor:
                            questionados.add(codigo)
                            erros = [
                                f"você testou '{melhor}', que recupera mais em todas as chances. Registre essa, ou mande a "
                                "mesma de novo com o motivo que a torna melhor"
                            ]
                    if not erros:
                        aceitas[codigo] = diretriz
                else:
                    erros = politica.conferir_escolhas(diretriz, casos)
                    if not erros:
                        nome = _nome_da_escolha(diretriz)
                        testadas[codigo][nome] = _medir(casos, diretriz, base, codigo)
                        testes.append(f"{proposta['grupo']}: {nome} -> {_nas_chances(casos, diretriz, base, codigo)}")
                achados = [f"{proposta['grupo']}: {erro}" for erro in erros]
                problemas += achados
                recusas += achados if registra else []
        if len(aceitas) == len(grupos):
            break
        if not chamadas:
            problemas.append("chame uma das ferramentas, com JSON válido")
    faltam = [codigo for codigo in grupos if codigo not in aceitas]
    return aceitas, {"simulacoes": len(testes), "recusas": recusas, "sem_diretriz": faltam, "questionados": len(questionados)}


def _montar(proposta: Mapping) -> dict:
    """Do formato da ferramenta para o do arquivo."""
    emails = proposta.get("emails")
    emails = [m for m in emails if isinstance(m, dict)] if isinstance(emails, list) else []
    campos = ("acao", "reembolsar_ate", "cuidados", "quem", "confianca", "complexidade", "motivo")
    return {
        **{c: proposta[c] for c in campos if c in proposta},
        "mensagens": {str(m.get("acao")): {"assunto": m.get("assunto"), "texto": m.get("texto")} for m in emails},
    }


def _nome_da_escolha(d: Mapping) -> str:
    cuidados = ", ".join(d["cuidados"]) or "sem cuidado"
    reembolso = f", reembolsar até {reais(d['reembolsar_ate'])}" if d["reembolsar_ate"] else ""
    return f"{d['acao']}{reembolso}, {cuidados}"


def _situacao(inicio: str, testes: list[str], aceitas: list[str], problemas: list[str]) -> str:
    linhas = [inicio]
    if testes:
        linhas.append("Já simulado:")
        linhas += [f"- {teste}" for teste in testes]
    if aceitas:
        linhas.append(f"Já registrados, não mande de novo: {', '.join(aceitas)}.")
    if problemas:
        linhas.append("Recusado. Corrija e mande de novo só o que falta:")
        linhas += [f"- {p}" for p in problemas]
    return "\n".join(linhas)

