"""Estados de um caso em acompanhamento, a política que decide o passo e as travas.

O caso anda por dias úteis, contados a partir de hoje (dia 0). A IA só diz o que uma resposta
quer dizer; o passo, os prazos, os limites e o que gasta dinheiro são sempre do código.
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
# Leitura da IA -> (passo, ação a aprovar ou motivo do encerramento). Segue a seção 4 de
# docs/agente-acompanhamento.md. O que não está aqui vai para uma pessoa.
POLITICA: dict[str, dict[str, tuple[str, str | None]]] = {
    "endereco": {
        "informou_endereco": ("repassar", None),
        "endereco_incompleto": ("responder", None),
        "quer_cancelar": ("propor_aprovacao", "reembolsar"),
        "reclamacao_grave": ("escalar", None),
    },
    "pagamento": {
        "diz_que_pagou": ("escalar", None),
        "vai_pagar": ("responder", None),
        "desistiu": ("encerrar", "nao_pago"),
    },
    "sem_estoque": {
        "quer_esperar": ("escalar", None),
        "quer_outro_produto": ("escalar", None),
        "quer_cancelar": ("propor_aprovacao", "reembolsar"),
        "pergunta_prazo": ("escalar", None),
    },
    "atraso_entregue": {
        "satisfeito": ("encerrar", "resolvido"),
        "problema_no_produto": ("escalar", None),
        "reclamacao": ("escalar", None),
    },
    "transportadora": {
        "nova_previsao": ("aguardar_entrega", None),
        "confirmou_entrega": ("encerrar", "resolvido"),
        "extraviado": ("propor_aprovacao", "reenviar"),
        "problema_no_endereco": ("responder", None),  # ao cliente
        "sem_informacao": ("responder", None),
    },
}
VAI_PARA_PESSOA = re.compile(r"procon|reclame\s+aqui|advogad", re.IGNORECASE)

# Por que o caso depende de uma pessoa. Frases genéricas, que vão para a tela.
SEM_RETORNO = "Ninguém respondeu dentro do prazo."
LIMITE_DE_MENSAGENS = "O caso chegou ao limite de mensagens."
AMEACA = "A resposta cita Procon, Reclame Aqui ou advogado."
SEM_LEITURA = "Não há leitura da IA para esta resposta."
SEM_CERTEZA = "O agente não teve certeza sobre a resposta."
PEDE_DECISAO = "A resposta pede uma decisão que o agente não toma."
NAO_CONFERE = "A informação lida não está na resposta recebida."
FORA_DA_POLITICA = "A resposta não se encaixa nos casos que o agente conduz."
REENVIO_SEM_RETORNO = "A transportadora não respondeu e o atraso é longo; reenviar precisa de aprovação."
MOTIVO_DA_PROPOSTA = {
    "reenviar": "A transportadora deu a carga como extraviada; reenviar precisa de aprovação.",
    "reembolsar": "O cliente pediu o cancelamento; reembolsar precisa de aprovação.",
}
# O código da regra por trás de cada motivo, para a tela agrupar.
REGRA_DO_MOTIVO = {
    SEM_RETORNO: "sem_retorno",
    LIMITE_DE_MENSAGENS: "limite_de_mensagens",
    AMEACA: "ameaca",
    SEM_LEITURA: "sem_leitura",
    SEM_CERTEZA: "sem_certeza",
    PEDE_DECISAO: "pede_decisao",
    NAO_CONFERE: "nao_confere",
    FORA_DA_POLITICA: "fora_da_politica",
    REENVIO_SEM_RETORNO: "so_atraso",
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
    """Executa o passo que a política dá para a leitura. Devolve se a leitura da IA foi usada."""
    if VAI_PARA_PESSOA.search(resposta):
        escalar(caso, dia, AMEACA)
        return False
    if leitura is None:
        escalar(caso, dia, SEM_LEITURA)
        return False
    caso.lido_pela_ia = True
    lido = leitura["leitura"]
    if leitura["confianca"] == "baixa":
        escalar(caso, dia, SEM_CERTEZA)
    elif lido not in POLITICA[caso.tipo]:
        escalar(caso, dia, FORA_DA_POLITICA)
    else:
        _seguir(caso, lido, leitura.get("informacao", "").strip(), resposta, dia)
    return True


def _seguir(caso: Caso, lido: str, copiada: str, resposta: str, dia: int) -> None:
    passo, detalhe = POLITICA[caso.tipo][lido]
    if passo in ("repassar", "aguardar_entrega") and (not copiada or copiada not in resposta):
        escalar(caso, dia, NAO_CONFERE)  # a informação precisa estar, letra por letra, no que foi recebido
    elif passo == "aguardar_entrega":
        _esperar_entrega(caso, dia, passo)
    elif passo == "propor_aprovacao" and detalhe == "reenviar":
        _tratar_extravio(caso, dia)
    elif passo == "propor_aprovacao":
        _propor(caso, dia, detalhe, MOTIVO_DA_PROPOSTA[detalhe])
    elif passo == "encerrar":
        _encerrar(caso, dia, detalhe)
    elif passo == "escalar":
        escalar(caso, dia, PEDE_DECISAO)
    else:
        _mandar_mensagem(caso, passo, lido, dia)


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
