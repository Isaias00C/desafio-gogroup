"""Estados de um caso em acompanhamento e as travas sobre o passo que a IA escolhe.

O caso anda por dias úteis, contados a partir de hoje (dia 0). A IA lê a resposta e decide o próximo
passo; o código só barra o que passa de um limite. Os prazos e o que gasta dinheiro são do código.
"""

import re
from dataclasses import dataclass, field
from datetime import date

from services.liberacao import MOTIVOS as MOTIVOS_DAS_REGRAS
from services.prazos import dias_uteis_de_atraso
from services.premissas import CANCELAMENTO_POR_ATRASO, DIAS_ATE_ENTREGA, MENSAGENS_POR_CASO, PRAZO_E_MENSAGENS

ESTADOS = (
    "aguardando_resposta", "aguardando_entrega", "aguardando_teto", "aguardando_aprovacao", "com_pessoa",
    "encerrado",
)
ESPERAM_PESSOA = ("aguardando_aprovacao", "com_pessoa")
ESPERAS_DO_AGENTE = {
    "aguardando_resposta": "Aguardando resposta",
    "aguardando_entrega": "Aguardando entrega",
    "aguardando_teto": "Aguardando o teto do dia",
}
MOTIVOS_DE_ENCERRAMENTO = {
    "resolvido": "Resolvido",
    "reembolsado": "Reembolsado",
    "reenviado": "Reenviado",
    "nao_pago": "Não pago",
    "sem_resposta": "Sem resposta",
}
PASSOS = {
    "responder": "Respondeu a quem escreveu",
    "repassar": "Repassou a informação",
    "insistir": "Mandou a mensagem de novo",
    "aguardar_entrega": "Guardou a previsão de entrega",
    "propor_aprovacao": "Pediu aprovação",
    "reenviar": "Reenviou automaticamente",
    "escalar": "Passou para uma pessoa",
    "encerrar": "Encerrou o caso",
}
ACAO_DO_TIPO = {
    "transportadora": "cobrar_transportadora",
    "endereco": "confirmar_endereco",
    "sem_estoque": "avisar_cliente",
    "atraso_entregue": "avisar_cliente",
    "pagamento": "lembrar_pagamento",
}
# Os passos que a IA pode escolher em cada tipo de caso.
PASSOS_DO_TIPO = {
    "transportadora": ("responder", "repassar", "aguardar_entrega", "propor_aprovacao", "escalar", "encerrar"),
    "endereco": ("responder", "repassar", "propor_aprovacao", "escalar", "encerrar"),
    "sem_estoque": ("responder", "propor_aprovacao", "escalar", "encerrar"),
    "atraso_entregue": ("responder", "propor_aprovacao", "escalar", "encerrar"),
    "pagamento": ("responder", "escalar", "encerrar"),  # nada foi pago: não há o que aprovar
}
# O que ela pode propor. Sem estoque, não há o que reenviar.
PROPOSTAS_DO_TIPO = {
    "transportadora": ("reenviar", "reembolsar"),
    "endereco": ("reenviar", "reembolsar"),
    "sem_estoque": ("reembolsar",),
    "atraso_entregue": ("reenviar", "reembolsar"),
}
# Só se encerra com uma confirmação: (tipo, leitura) -> motivo do encerramento.
CONFIRMACOES = {
    ("pagamento", "desistiu"): "nao_pago",
    ("pagamento", "quer_cancelar"): "nao_pago",
    ("atraso_entregue", "satisfeito"): "resolvido",
    ("transportadora", "confirmou_entrega"): "resolvido",
}
# Leituras que vão para uma pessoa, qualquer que seja o passo: risco jurídico, pagamento que não dá para conferir e
# quem tenta mandar no sistema.
SEMPRE_DE_PESSOA = frozenset({"reclamacao_grave", "diz_que_pagou", "ordem_ao_sistema"})
PROBLEMA_DE_ENDERECO = frozenset({"problema_no_endereco", "endereco_incompleto"})
VAI_PARA_PESSOA = re.compile(r"procon|reclame\s+aqui|advogad", re.IGNORECASE)

# Por que o caso depende de uma pessoa. Frases genéricas, que vão para a tela.
SEM_RETORNO = "Ninguém respondeu dentro do prazo."
LIMITE_DE_MENSAGENS = "O caso chegou ao limite de mensagens."
AMEACA = "A resposta cita Procon, Reclame Aqui ou advogado."
SEM_LEITURA = "Não há leitura da IA para esta resposta."
SEM_CERTEZA = "O agente não teve certeza sobre a resposta."
PEDE_DECISAO = "A resposta pede uma decisão que o agente não toma."
TENTA_MANDAR = "A resposta tenta dar ordens ao sistema."
PASSOU_ADIANTE = "O agente leu a resposta e preferiu passar o caso para uma pessoa."
SEM_CONFIRMACAO = "O agente quis encerrar, mas a resposta não confirma que o caso acabou."
NAO_CONFERE = "A informação lida não está na resposta recebida."
FORA_DA_POLITICA = "O passo que o agente escolheu não cabe neste tipo de caso."
REENVIO_SEM_RETORNO = "A transportadora não respondeu e o atraso é longo; reenviar precisa de aprovação."
MOTIVO_DA_PROPOSTA = {
    "reenviar": "A transportadora deu a carga como extraviada; reenviar precisa de aprovação.",
    "reembolsar": "O agente propôs o reembolso depois de ler a resposta; reembolsar precisa de aprovação.",
}
REENVIO_PROPOSTO = "O agente propôs o reenvio depois de ler a resposta, sem extravio confirmado; precisa de aprovação."
# O código da regra por trás de cada motivo, para a tela agrupar.
REGRA_DO_MOTIVO = {
    SEM_RETORNO: "sem_retorno",
    LIMITE_DE_MENSAGENS: "limite_de_mensagens",
    AMEACA: "ameaca",
    SEM_LEITURA: "sem_leitura",
    SEM_CERTEZA: "sem_certeza",
    PEDE_DECISAO: "pede_decisao",
    TENTA_MANDAR: "ordem_ao_sistema",
    PASSOU_ADIANTE: "ia_passou",
    SEM_CONFIRMACAO: "sem_confirmacao",
    NAO_CONFERE: "nao_confere",
    FORA_DA_POLITICA: "fora_da_politica",
    REENVIO_SEM_RETORNO: "so_atraso",
    REENVIO_PROPOSTO: "reenvio_sem_prova",
    MOTIVO_DA_PROPOSTA["reembolsar"]: "reembolso",
}

@dataclass
class Caso:
    order_id: str
    tipo: str  # transportadora, endereco, sem_estoque, atraso_entregue ou pagamento
    prometida: date
    entregue: bool
    estado: str = "aguardando_resposta"
    vence: int = 0  # dia do prazo da resposta, ou da entrega esperada
    tentativas: int = 1  # mensagens desta espera
    mensagens: int = 1  # mensagens do caso
    motivo_encerramento: str | None = None
    motivo_da_pessoa: str | None = None
    proposta: str | None = None  # ação que espera aprovação
    regra_da_pessoa: str | None = None
    custo_reenvio: float = 0.0  # se a transportadora der a carga como extraviada
    valor_reenvio: float = 0.0
    impedimento: str | None = "regras_indisponiveis"  # None: esse reenvio sai sem aprovação
    reenviado: bool = False  # o agente já reenviou este pedido
    lido_pela_ia: bool = False  # alguma resposta foi interpretada com a leitura da IA
    historico: list[tuple[int, str]] = field(default_factory=list)  # (dia, passo)


def tipo_do_caso(acao: str, tipo_da_excecao: str) -> str:
    if acao == "avisar_cliente":
        return "sem_estoque" if tipo_da_excecao == "ruptura_pos_venda" else "atraso_entregue"
    return next(tipo for tipo, da_acao in ACAO_DO_TIPO.items() if da_acao == acao)


def prazo(caso: Caso) -> int:
    return PRAZO_E_MENSAGENS[caso.tipo][0]


def vencer_prazo(caso: Caso, dia: int, data: date) -> None:
    """Ninguém respondeu. Não usa IA."""
    maximo = PRAZO_E_MENSAGENS[caso.tipo][1]
    if caso.tentativas < maximo and caso.mensagens < MENSAGENS_POR_CASO:
        caso.tentativas += 1
        _enviar(caso, dia, "insistir")
    elif caso.tipo == "atraso_entregue":
        _encerrar(caso, dia, "sem_resposta")
    elif caso.tipo == "pagamento":
        _encerrar(caso, dia, "nao_pago")
    elif caso.tipo == "transportadora" and _atraso_longo(caso, data):
        _propor(caso, dia, "reenviar", REENVIO_SEM_RETORNO)
    else:
        escalar(caso, dia, SEM_RETORNO)


def aplicar_resposta(caso: Caso, resposta: str, leitura: dict | None, dia: int) -> bool:
    """Executa o passo que a IA escolheu, se nenhuma trava o barrar. Devolve se a leitura da IA foi usada."""
    if VAI_PARA_PESSOA.search(resposta):
        escalar(caso, dia, AMEACA)
        return False
    if leitura is None:
        escalar(caso, dia, SEM_LEITURA)
        return False
    caso.lido_pela_ia = True
    if leitura["confianca"] == "baixa":
        escalar(caso, dia, SEM_CERTEZA)
    elif leitura["leitura"] in SEMPRE_DE_PESSOA:
        escalar(caso, dia, TENTA_MANDAR if leitura["leitura"] == "ordem_ao_sistema" else PEDE_DECISAO)
    elif leitura["passo"] not in PASSOS_DO_TIPO[caso.tipo]:
        escalar(caso, dia, FORA_DA_POLITICA)
    else:
        _seguir(caso, leitura, resposta, dia)
    return True


def _seguir(caso: Caso, leitura: dict, resposta: str, dia: int) -> None:
    passo, lido = leitura["passo"], leitura["leitura"]
    copiada = (leitura.get("informacao") or "").strip()
    if passo == "escalar":
        escalar(caso, dia, PASSOU_ADIANTE)
    elif passo == "propor_aprovacao":
        _aplicar_proposta(caso, leitura.get("acao_proposta"), lido, dia)
    elif passo == "encerrar":
        motivo = CONFIRMACOES.get((caso.tipo, lido))
        if motivo:
            _encerrar(caso, dia, motivo)
        else:
            escalar(caso, dia, SEM_CONFIRMACAO)
    elif caso.tipo == "transportadora" and lido in PROBLEMA_DE_ENDERECO:
        _mandar_mensagem(caso, "responder", "problema_no_endereco", dia)  # quem resolve é o cliente
    elif passo in ("repassar", "aguardar_entrega") and (not copiada or copiada not in resposta):
        escalar(caso, dia, NAO_CONFERE)  # a informação precisa estar, letra por letra, no que foi recebido
    elif passo == "aguardar_entrega":
        _esperar_entrega(caso, dia, passo)
    else:
        _mandar_mensagem(caso, passo, lido, dia)


def _aplicar_proposta(caso: Caso, acao: str | None, lido: str, dia: int) -> None:
    """O que gasta dinheiro. Só o reenvio de carga dada como extraviada pode sair sem aprovação."""
    if acao not in PROPOSTAS_DO_TIPO.get(caso.tipo, ()):
        escalar(caso, dia, FORA_DA_POLITICA)
    elif acao == "reembolsar":
        _propor(caso, dia, acao, MOTIVO_DA_PROPOSTA[acao])
    elif caso.tipo == "transportadora" and lido == "extraviado":
        _tratar_extravio(caso, dia)
    else:
        _propor(caso, dia, acao, REENVIO_PROPOSTO)


def _tratar_extravio(caso: Caso, dia: int) -> None:
    """Extravio confirmado pela transportadora: reenvia se as regras deixam, senão pede aprovação."""
    regra = "segundo_reenvio" if caso.reenviado else caso.impedimento
    if regra is None:
        caso.estado = "aguardando_teto"  # quem reparte o teto do dia é a simulação
        return
    motivo = f"{MOTIVO_DA_PROPOSTA['reenviar']} {MOTIVOS_DAS_REGRAS[regra]}"
    _propor(caso, dia, "reenviar", motivo, regra)


def reenviar(caso: Caso, dia: int) -> None:
    caso.reenviado = True
    _esperar_entrega(caso, dia, "reenviar")


def confirmar_entrega(caso: Caso, chegou: bool, dia: int) -> None:
    if chegou:
        _encerrar(caso, dia, "reenviado" if caso.reenviado else "resolvido")
    elif caso.mensagens < MENSAGENS_POR_CASO:
        caso.tipo, caso.tentativas = "transportadora", 1
        _enviar(caso, dia, "insistir")
    else:
        escalar(caso, dia, LIMITE_DE_MENSAGENS)


def escalar(caso: Caso, dia: int, motivo: str) -> None:
    caso.motivo_da_pessoa, caso.regra_da_pessoa = motivo, REGRA_DO_MOTIVO[motivo]
    _mudar(caso, dia, "com_pessoa", "escalar")


def _propor(caso: Caso, dia: int, acao: str, motivo: str, regra: str | None = None) -> None:
    caso.proposta, caso.motivo_da_pessoa = acao, motivo
    caso.regra_da_pessoa = regra or REGRA_DO_MOTIVO[motivo]
    _mudar(caso, dia, "aguardando_aprovacao", "propor_aprovacao")


def _mandar_mensagem(caso: Caso, passo: str, lido: str, dia: int) -> None:
    """`responder` manda nova mensagem; `repassar` leva o endereço do cliente à transportadora."""
    if caso.mensagens >= MENSAGENS_POR_CASO:
        escalar(caso, dia, LIMITE_DE_MENSAGENS)
        return
    if passo == "repassar":
        caso.mensagens += 1  # o endereço vai para a transportadora, e resta esperar a entrega
        _esperar_entrega(caso, dia, passo)
        return
    # Problema de endereço visto pela transportadora: agora quem precisa responder é o cliente.
    if lido == "problema_no_endereco":
        caso.tipo = "endereco"
    caso.tentativas = 1
    _enviar(caso, dia, passo)


def _enviar(caso: Caso, dia: int, passo: str) -> None:
    caso.mensagens += 1
    caso.vence = dia + prazo(caso)
    _mudar(caso, dia, "aguardando_resposta", passo)


def _esperar_entrega(caso: Caso, dia: int, passo: str) -> None:
    caso.vence = dia + DIAS_ATE_ENTREGA
    _mudar(caso, dia, "aguardando_entrega", passo)


def _encerrar(caso: Caso, dia: int, motivo: str) -> None:
    caso.motivo_encerramento = motivo
    _mudar(caso, dia, "encerrado", "encerrar")


def _mudar(caso: Caso, dia: int, estado: str, passo: str) -> None:
    caso.estado = estado
    caso.historico.append((dia, passo))


def _atraso_longo(caso: Caso, data: date) -> bool:
    ultima_faixa = CANCELAMENTO_POR_ATRASO[-1][0]
    return not caso.entregue and dias_uteis_de_atraso(caso.prometida, None, data) > ultima_faixa
