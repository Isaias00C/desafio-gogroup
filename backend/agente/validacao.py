"""Confere a decisão que o modelo registrou antes de ela chegar à tela.

Cada problema vira uma frase, que volta para o modelo corrigir. A lista vazia quer dizer
que a decisão pode ser usada.
"""

import json
import re
from collections.abc import Sequence
from datetime import datetime

from agente.fatos import contradicoes, descrever, dias_em_aberto_citados
from services.decisao import REQUER_APROVACAO, ROTULOS
from services.pedidos import Pedido
from services.prazos import HOJE
from services.risco import Opcao
from utils import rotulos
from utils.formato import reais

TEXTOS = {"diagnostico": 900, "justificativa": 900}  # tamanho máximo
MOTIVO_PARA_PESSOA = 300
DESTINATARIOS = ("cliente", "transportadora", "cd")
CONFIANCAS = ("alta", "media", "baixa")
DESTINATARIO_DA_ACAO = {
    "cobrar_transportadora": "transportadora",
    "avisar_cliente": "cliente",
    "confirmar_endereco": "cliente",
    "lembrar_pagamento": "cliente",
    "encerrar_alarme_falso": "cd",
    "reenviar": "cliente",
    "refazer_personalizacao": "cliente",
    "reembolsar": "cliente",
}
# Sem isto, a mensagem não cumpre o papel da ação.
PRECISA_FALAR_DE = {
    "confirmar_endereco": ("o endereço completo", re.compile(r"endereço", re.IGNORECASE)),
    "lembrar_pagamento": ("o pagamento", re.compile(r"pagamento", re.IGNORECASE)),
    "cobrar_transportadora": ("a localização do pedido", re.compile(r"localiza|onde está", re.IGNORECASE)),
}
EM_ANALISE = re.compile(r"\b(?:solução|caso|pedido)\s+(?:\w+\s+)?em\s+análise\b", re.IGNORECASE)

_NUMERO = r"-?\d[\d.,]*\d|-?\d"
DINHEIRO = re.compile(rf"R\$\s*({_NUMERO})|({_NUMERO})\s*reais\b", re.IGNORECASE)
ITEM_DE_LISTA = re.compile(r"^[ \t]*\d{1,2}[.)][ \t]+", re.MULTILINE)
DATA = re.compile(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b")
LINK_OU_CONTATO = re.compile(
    r"https?:|www\.|\w\.com\b|\S+@\S+|\b0800\b|\(\d{2}\)\s*\d|\b\d{4,5}-\d{4}\b", re.IGNORECASE
)
LACUNA = re.compile(r"\[[^\]]*\]|\{[^}]*\}|<[^>]*>|_{3,}|\bX{3,}\b")
CODIGO = re.compile(r"\b(?=[A-Z0-9-]*\d)(?=[A-Z0-9-]*[A-Z])[A-Z0-9-]{8,}\b")
SAUDACAO = re.compile(  # só vale como nome se a pontuação vem logo depois
    r"\b(?:Olá|Oi|Prezad[oa]s?|Car[oa]s?|Sr\.?|Sra\.?|Bom dia|Boa tarde) ?,? "
    r"([A-ZÀ-Ý][\wÀ-ÿ']+)(?: [A-ZÀ-Ý][\wÀ-ÿ']+)*(?=[,.!:\n]|$)"
)
DESPEDIDA = re.compile(
    r"(?:Atenciosamente|Abraços?|Obrigad[oa]|Um abraço|Cordialmente)\s*[,.!]?\s*\n+\s*(.+)", re.IGNORECASE
)
NAO_SAO_NOMES = frozenset({
    "cliente", "equipe", "time", "parceiro", "parceiros", "transportadora", "tudo", "boa", "bom", "agradecemos",
    "senhor", "senhora", "responsável", "operação", "operações", "cd", "logística", "somos", "aqui", "esperamos",
})
QUEM_ASSINA = re.compile(r"equipe|time|atendimento|opera|log[ií]stica|relacionamento", re.IGNORECASE)

_QUANTIDADE = r"(?:\d+|uma?|dois|duas|tr[êe]s|quatro|cinco|seis|sete|oito|dez|quinze|poucos|alguns)"
PRAZO = re.compile(
    rf"\b(?:em|até|dentro de|no prazo de|nos? próximos?|nas próximas)\s+(?:até\s+)?{_QUANTIDADE}"
    r"(?:\s+(?:a|ou)\s+\w+)?\s+(?:dias?|horas?|semanas?)\b|\bainda hoje\b|\bamanhã\b",
    re.IGNORECASE,
)
# Antes da aprovação, a mensagem ao cliente não pode nem sugerir qual será a solução.
SOLUCAO = re.compile(
    r"\b(?:reenvi\w*|reembols\w*|estorn\w*|refaz\w*|refar\w*|refeit\w*|troca\w*|substitu\w*|aprovad\w*|"
    r"(?:enviar|enviare|envie|providenci|produzir|repor|repo)\w*|garanti\w*|"
    r"nov[oa]s?\s+(?:envio|produto|unidade|item|itens|pedido|produção|remessa)|"
    r"(?:devolver|devolução\s+d)\w*\s+(?:\w+\s+)?(?:valor|dinheiro)|você\s+(?:receberá|vai\s+receber))",
    re.IGNORECASE,
)
# Numa mensagem que sai sem ninguém revisar, a IA não oferece o que a regra não liberou.
PROMESSA = re.compile(
    r"\b(?:reembols\w*|estorn\w*|reenvi\w*|desconto\w*|cupo(?:m|ns)|gr[aá]tis|gratuit\w*|sem custo|garant\w*|"
    r"indeniz\w*)",
    re.IGNORECASE,
)
REEMBOLSO = re.compile(r"\b(?:reembols|estorn)\w*", re.IGNORECASE)
# Os dados não dizem quando o rastreio parou: a data do registro não serve para isso.
ULTIMA_ATUALIZACAO = re.compile(r"\b(?:atualiza\w+|movimenta\w+)\s+(?:\w+\s+){0,2}?(?:desde|há)\b", re.IGNORECASE)
# O mesmo dito com "parado". "Atrasado desde" a data prometida é outra coisa, e é verdade.
_SEM_ANDAR = r"\b(?:parad[oa]s?|parou|sem\s+(?:avan\w+|andamento|movimento)|não\s+avanç\w+)"
_TEMPO = (
    r"(?:(?:(?:mais|cerca)\s+de|quase|pelo\s+menos)\s+)?(?:(?!quanto\b)[\wÀ-ÿ]+\s+)?"
    r"(?:dias?|semanas?|horas?|m[eê]s(?:es)?|tempo)\b"
)
_DESDE = rf"\b(?:desde\b(?!\s+quando)|(?:há|faz)\s+{_TEMPO})"
PARADO_DESDE = re.compile(
    rf"{_SEM_ANDAR}(?:\s+(?!atras)[\wÀ-ÿ-]+){{0,4}}?\s+{_DESDE}|"
    # Na ordem inversa, só no começo da frase: "atrasado desde o dia tal e parado" não entra.
    rf"(?:^|(?<=[.!?;:\n]))\s*{_DESDE}(?:(?!atras)[^.!?;:\n]){{0,40}}?{_SEM_ANDAR}",
    re.IGNORECASE,
)
PERIODO = re.compile(
    r"\brecente(?:s|mente)?\b|"
    r"\bn?est[ea]\s+(?:mês|semana|ano)\b|\b(?:últim[oa]s?|próxim[oa]s?)\s+(?:(?!12\b)\d+\s+)?(?:dias?|semanas?|mês|meses)\b",
    re.IGNORECASE,
)
ASSUNTO_INTERNO = re.compile(
    r"valor recuper|valor em risco|perda esperada|recompra|alto valor|receita acumulada|ticket médio|"
    r"\bIMP-\d|\bCD\d\b|\blotes?\b|\bimpressora\b|\bmargem\b|alarme falso|inteligência artificial",
    re.IGNORECASE,
)
# O modelo usa hífens e espaços especiais, que atrapalham a conferência e a cópia do texto.
TIPOGRAFIA = str.maketrans({"\u2010": "-", "\u2011": "-", "\u00a0": " ", "\u202f": " ", "\u2009": " "})
ROTULO_DO_CODIGO = {c: r.lower() for nomes in (rotulos.TIPOS, rotulos.STATUS, ROTULOS) for c, r in nomes.items()}
NOME_DE_CAMPO = re.compile(r"\b[a-z]+_[a-z_]+\b")


def ler_argumentos(argumentos: object) -> dict | None:
    try:
        dados = json.loads(argumentos) if isinstance(argumentos, str) else argumentos
    except ValueError:
        return None
    return _limpar(dados) if isinstance(dados, dict) else None


def _limpar(valor):
    """Troca os espaços e hífens especiais e, nas frases, os códigos conhecidos pelos rótulos."""
    if isinstance(valor, dict):
        return {chave: _limpar(v) for chave, v in valor.items()}
    if isinstance(valor, list):
        return [_limpar(v) for v in valor]
    if not isinstance(valor, str):
        return valor
    texto = valor.translate(TIPOGRAFIA).strip()
    # Sem espaço é um código, como o da decisão, e fica como está.
    return NOME_DE_CAMPO.sub(lambda nome: ROTULO_DO_CODIGO.get(nome[0], nome[0]), texto) if " " in texto else texto


def validar_email(email: dict, acao: str, destinatario: str, pedido: Pedido, fatos: str) -> list[str]:
    """O e-mail que a IA manda sozinha. `fatos` é tudo o que ela recebeu; o destinatário é o da regra."""
    if email.get("destinatario") not in DESTINATARIOS:
        return ["destinatario precisa ser cliente, transportadora ou cd"]
    if not (_texto(email.get("assunto"), 150) and _texto(email.get("texto"), 1800)):
        return ["o assunto precisa ter até 150 caracteres e o texto até 1800, nenhum dos dois vazio"]
    texto = f"{email['assunto']}\n{email['texto']}"
    erros = _validar_citacoes(texto, fatos) + contradicoes(texto, pedido)
    reembolsa = acao == "reembolsar"  # quando a ação é reembolsar, dizer isso é o conteúdo do e-mail
    oferta = REEMBOLSO.sub("", texto) if reembolsa else texto
    promessa = PROMESSA.search(oferta) if destinatario == "cliente" else None
    if promessa:
        erros.append(f"a mensagem ao cliente não pode prometer nem oferecer nada ('{promessa[0]}')")
    erros += _parado_sem_prova(texto)
    return erros + _validar_mensagem(email, acao, pedido, fatos, destinatario, decidida=reembolsa)


def _parado_sem_prova(texto: str) -> list[str]:
    achado = ULTIMA_ATUALIZACAO.search(texto) or PARADO_DESDE.search(texto)
    if not achado:
        return []
    return [f"não se sabe desde quando o rastreio ou o pedido parou: tire '{achado[0].strip()}' e a data ou o período"]


def validar(decisao: dict, pedido: Pedido, opcoes: Sequence[Opcao], consultado: str) -> list[str]:
    """`consultado` é o texto devolvido pelas ferramentas nesta investigação."""
    erros = _validar_campos(decisao, opcoes)
    if erros:
        return erros
    mensagem = decisao["mensagem"]
    textos = [decisao["diagnostico"], decisao["justificativa"], *decisao["evidencias"]]
    textos += [mensagem["assunto"], mensagem["texto"]]
    texto = "\n".join(textos)
    for origem, codigo in (("lote", pedido.lote), ("impressora", pedido.maquina)):
        if codigo and codigo in texto and f"{origem} {codigo}".lower() not in consultado.lower():
            erros.append(f"não há ligação conhecida entre o problema e {origem} {codigo}: não cite")
    erros += _validar_citacoes(texto, consultado) + contradicoes(texto, pedido)
    esperado = DESTINATARIO_DA_ACAO[decisao["decisao"]]
    return erros + _validar_mensagem(mensagem, decisao["decisao"], pedido, consultado, esperado)


def _texto(valor: object, maximo: int) -> bool:
    return isinstance(valor, str) and 0 < len(valor.strip()) <= maximo


def _validar_campos(d: dict, opcoes: Sequence[Opcao]) -> list[str]:
    possiveis = [o.acao for o in opcoes]
    erros = []
    if d.get("decisao") not in possiveis:
        erros.append(f"decisao precisa ser uma destas: {', '.join(possiveis)}")
    if d.get("confianca") not in CONFIANCAS:
        erros.append("confianca precisa ser alta, media ou baixa")
    for campo, maximo in TEXTOS.items():
        if not _texto(d.get(campo), maximo):
            erros.append(f"{campo} precisa ser um texto de até {maximo} caracteres")
    evidencias = d.get("evidencias")
    if not (isinstance(evidencias, list) and 1 <= len(evidencias) <= 8 and all(_texto(e, 400) for e in evidencias)):
        erros.append("evidencias precisa ser uma lista de 1 a 8 textos curtos")
    mensagem = d.get("mensagem")
    if not isinstance(mensagem, dict):
        return [*erros, "mensagem precisa ter destinatario, assunto e texto"]
    if mensagem.get("destinatario") not in DESTINATARIOS:
        erros.append("mensagem.destinatario precisa ser cliente, transportadora ou cd")
    if not _texto(mensagem.get("assunto"), 150):
        erros.append("mensagem.assunto precisa ser um texto de até 150 caracteres")
    if not _texto(mensagem.get("texto"), 1800):
        erros.append("mensagem.texto precisa ser um texto de até 1800 caracteres")
    return erros


def valores_citados(texto: str) -> dict[str, float | None]:
    """Cada valor em reais do texto, sem sinal. Nulo se não estiver no formato brasileiro."""
    achados = {}
    for encontrado in DINHEIRO.finditer(texto):
        numero = (encontrado[1] or encontrado[2]).lstrip("-")
        brasileiro = re.fullmatch(r"(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{1,2})?", numero)
        achados[numero] = float(numero.replace(".", "").replace(",", ".")) if brasileiro else None
    return achados


def _validar_citacoes(texto: str, consultado: str) -> list[str]:
    erros = []
    conhecidos = {valor for valor in valores_citados(consultado).values() if valor is not None}
    for numero, valor in valores_citados(texto).items():
        if valor is None:
            erros.append(f"o valor {numero} está fora do formato R$ 1.234,56")
        elif valor not in conhecidos:
            erros.append(f"o valor R$ {numero} não está nos dados consultados; copie os valores sem calcular outros")
    datas = {_normalizar_data(d) for d in DATA.findall(consultado)}
    for data in sorted(set(DATA.findall(texto))):
        if _normalizar_data(data) not in datas:
            erros.append(f"a data {data} não está nos dados consultados")
    for numero in sorted(_numeros_soltos(texto) - _numeros_soltos(consultado) - {"1"}):
        erros.append(f"o número {numero} não está nos dados consultados")
    for periodo in PERIODO.findall(texto):
        erros.append(f"'{periodo}' não está nos dados: as contagens não têm período")
    for dias in sorted(dias_em_aberto_citados(texto) - _dias_conhecidos(consultado)):
        erros.append(f"{dias} dias em aberto não confere com os dados")
    for campo in sorted(set(NOME_DE_CAMPO.findall(texto))):
        erros.append(f"o texto não pode citar o nome interno '{campo}'")
    return erros


def _numeros_soltos(texto: str) -> set[str]:
    """Inteiros que não fazem parte de valor, data, código nem numeram uma lista."""
    for padrao in (ITEM_DE_LISTA, DATA, re.compile(r"R\$\s*-?[\d.,]*\d"), re.compile(r"\b[\w-]*[A-Za-zÀ-ÿ_][\w-]*\b")):
        texto = padrao.sub(" ", texto)
    return set(re.findall(r"\d+", texto))


def _dias_conhecidos(consultado: str) -> set[int]:
    """Dias corridos até hoje desde cada data consultada, mais a mediana dos casos parecidos."""
    dias = {int(n) for n in re.findall(r'"mediana_de_dias_em_aberto": (\d+)', consultado)}
    for data in re.findall(r"\b\d{2}/\d{2}/\d{4}\b", consultado):
        dias.add((HOJE - datetime.strptime(data, "%d/%m/%Y").date()).days)
    return dias


def _normalizar_data(data: str) -> str:
    """Dia e mês bastam: todos os dados são do mesmo ano."""
    partes = data.split("/")
    try:
        return datetime(2026, int(partes[1]), int(partes[0])).strftime("%d/%m")
    except ValueError:
        return data


def validar_analise(
    decisao: dict,
    pedido: Pedido,
    acoes: Sequence[str],
    fatos: str,
    destinatario_da_acao: dict[str, str],
) -> list[str]:
    """A decisão da análise por pedido. Ação fora de `destinatario_da_acao` não tem mensagem."""
    erros = []
    if not isinstance(decisao.get("alarme_falso"), bool):
        erros.append("alarme_falso precisa ser true ou false")
    elif decisao["alarme_falso"] != pedido.alarme_falso:
        erros.append("alarme_falso contradiz os dados. O certo: " + " ".join(descrever(pedido)[:2]))
    if decisao.get("acao") not in acoes:
        erros.append(f"acao precisa ser uma destas: {', '.join(acoes)}")
    if decisao.get("confianca") not in CONFIANCAS:
        recebido = decisao.get("confianca")
        veio = "veio vazio" if recebido in (None, "") else f"veio como {recebido!r}"
        erros.append(
            f"o campo confianca {veio}. Mantenha o resto e preencha confianca com alta (caminho claro), "
            "media (falta confirmar algo) ou baixa (fatos contraditórios ou insuficientes)"
        )
    for campo, maximo in TEXTOS.items():
        if not _texto(decisao.get(campo), maximo):
            erros.append(f"{campo} precisa ser um texto de até {maximo} caracteres")
    passa = decisao.get("passar_para_pessoa")
    if not isinstance(passa, bool):
        erros.append("preencha passar_para_pessoa: false se você resolve o caso, true se uma pessoa precisa resolver")
    elif passa and not _texto(decisao.get("motivo_para_pessoa"), MOTIVO_PARA_PESSOA):
        erros.append(f"com passar_para_pessoa true, motivo_para_pessoa precisa ser um texto de até {MOTIVO_PARA_PESSOA} caracteres")
    if erros:
        return erros
    textos = [decisao["diagnostico"], decisao["justificativa"], decisao["motivo_para_pessoa"] if passa else ""]
    erros = _conferir_texto("\n".join(textos), pedido, fatos)
    acao = decisao["acao"]
    if destinatario_da_acao.get(acao) is None:
        return erros
    mensagem = decisao.get("mensagem")
    if not isinstance(mensagem, dict):
        return [*erros, f"a ação {acao} precisa de mensagem com destinatario, assunto e texto"]
    return erros + _conferir_mensagem(mensagem, acao, destinatario_da_acao[acao], pedido, fatos)


def campos_reprovados(
    decisao: dict, pedido: Pedido, fatos: str, destinatario_da_acao: dict[str, str]
) -> list[str]:
    """Numa decisão já gravada, os campos que a conferência de texto de agora recusa."""
    return list(problemas_do_texto(decisao, pedido, fatos, destinatario_da_acao))


def problemas_do_texto(
    decisao: dict, pedido: Pedido, fatos: str, destinatario_da_acao: dict[str, str]
) -> dict[str, list[str]]:
    """O que a conferência recusa em cada campo, em frases que servem de correção."""
    achados = {
        campo: _conferir_texto(decisao[campo], pedido, fatos)
        for campo in (*TEXTOS, "motivo_para_pessoa") if decisao.get(campo)
    }
    mensagem, acao = decisao.get("mensagem"), decisao.get("acao")
    destinatario = destinatario_da_acao.get(acao)
    if mensagem and destinatario:
        achados["mensagem"] = _conferir_mensagem(mensagem, acao, destinatario, pedido, fatos)
    return {campo: erros for campo, erros in achados.items() if erros}


def _conferir_texto(texto: str, pedido: Pedido, fatos: str) -> list[str]:
    return _validar_citacoes(texto, fatos) + contradicoes(texto, pedido) + _parado_sem_prova(texto)


def _conferir_mensagem(mensagem: dict, acao: str, destinatario: str, pedido: Pedido, fatos: str) -> list[str]:
    erros = validar_email(mensagem, acao, destinatario, pedido, fatos)
    if acao == "reembolsar" and not REEMBOLSO.search(str(mensagem.get("texto"))):
        erros.append("a mensagem precisa falar sobre o reembolso")
    return erros


def _validar_mensagem(
    mensagem: dict, acao: str, pedido: Pedido, consultado: str, esperado: str, decidida: bool = False
) -> list[str]:
    destinatario = mensagem["destinatario"]
    texto = f"{mensagem['assunto']}\n{mensagem['texto']}"
    erros = []

    if destinatario != esperado:
        erros.append(f"na decisão {acao}, a mensagem precisa ir para {esperado}")
    if pedido.order_id not in texto:
        erros.append("a mensagem precisa citar o número do pedido")
    assunto, padrao = PRECISA_FALAR_DE.get(acao, ("", None))
    if padrao and not padrao.search(mensagem["texto"]):
        erros.append(f"a mensagem precisa falar sobre {assunto}")
    if pedido.tipo == "ruptura_pos_venda" and acao == "avisar_cliente" and "estoque" not in texto.lower():
        erros.append("a mensagem precisa dizer que o produto está sem estoque e perguntar o que o cliente prefere")
    if acao not in REQUER_APROVACAO and destinatario == "cliente" and EM_ANALISE.search(texto):
        erros.append("esta ação não está em análise: faça o pedido ao cliente diretamente")
    if LINK_OU_CONTATO.search(texto):
        erros.append("a mensagem não pode ter link, e-mail nem telefone")
    if LACUNA.search(texto):
        erros.append("a mensagem não pode ter lacunas para preencher")
    for codigo in set(CODIGO.findall(texto)):
        if codigo not in consultado.upper():
            erros.append(f"o código {codigo} não existe nos dados consultados")
    if _tem_nome_inventado(texto, pedido):
        erros.append("a mensagem não pode citar nome de pessoa; use 'Olá' e assine como equipe da marca")

    interno = ASSUNTO_INTERNO.search(texto) if destinatario != "cd" else None
    if interno:
        erros.append(f"a mensagem não pode citar informação interna ('{interno[0]}')")
    if destinatario == "cliente":
        erros += _validar_mensagem_ao_cliente(texto, acao, pedido, decidida)
    return erros


def _tem_nome_inventado(texto: str, pedido: Pedido) -> bool:
    conhecidos = {p.casefold() for p in re.findall(r"[\wÀ-ÿ']+", f"{pedido.marca} {pedido.transportadora}")}
    for palavra in SAUDACAO.findall(texto):
        if palavra.casefold() not in NAO_SAO_NOMES | conhecidos:
            return True
    for assinatura in DESPEDIDA.findall(texto):
        palavras = {p.casefold() for p in re.findall(r"[\wÀ-ÿ']+", assinatura)}
        if not QUEM_ASSINA.search(assinatura) and not palavras <= conhecidos:
            return True
    return False


def _validar_mensagem_ao_cliente(texto: str, acao: str, pedido: Pedido, decidida: bool) -> list[str]:
    erros = []
    if any(valor != pedido.valor for valor in valores_citados(texto).values()):
        erros.append(f"na mensagem ao cliente, o único valor permitido é o do pedido ({reais(pedido.valor)})")
    prazo = PRAZO.search(texto)
    if prazo:
        erros.append(f"a mensagem ao cliente não pode dar prazo ('{prazo[0]}')")
    solucao = SOLUCAO.search(texto) if acao in REQUER_APROVACAO and not decidida else None
    if solucao:
        erros.append(
            f"a ação ainda depende de aprovação: tire '{solucao[0]}' da mensagem e do assunto e diga só que a "
            "solução está em análise"
        )
    return erros
