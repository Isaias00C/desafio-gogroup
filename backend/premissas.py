"""Todos os números que entram na conta. Os do desafio ficam em constantes; os nossos,
em `Premissas`, para os cenários poderem trocá-los."""

from dataclasses import dataclass

# Do desafio (parametros.md)
CAPACIDADE_DIA = 150
MINUTOS_POR_TRATATIVA = 12
CMV = 0.24
CUSTO_CONTATO = 9.00
CANCELAMENTO_POR_ATRASO = [(2, 0.04), (5, 0.10), (10, 0.22)]  # (até quantos dias, chance)
CANCELAMENTO_ATRASO_MAXIMO = 0.40
RECEITA_ALTO_VALOR = 1500.00
RECOMPRA_ALTO_VALOR = 0.70
RECOMPRA_DEMAIS = 0.28
QUEDA_RECOMPRA = 0.50

# Nossa: as ações que saem sozinhas e o status em que já se espera o destinatário. Nesse
# status, o pedido vai para uma pessoa.
STATUS_DE_ESPERA = {
    "cobrar_transportadora": "aguardando_transportadora",
    "confirmar_endereco": "aguardando_cliente",
    "avisar_cliente": "aguardando_cliente",
    "lembrar_pagamento": "aguardando_cliente",
}


@dataclass(frozen=True)
class Premissas:
    """Estimativas do projeto, que não estão nos dados do desafio."""

    chance_desistencia: float = 0.40
    recompras_por_cliente: float = 1.0
    eficacia_direta: float = 0.80
    eficacia_endereco: float = 0.50
    eficacia_indireta: float = 0.30

    def eficacia(self, acao: str) -> float:
        return {
            "reenviar": self.eficacia_direta,
            "refazer_personalizacao": self.eficacia_direta,
            "reembolsar": self.eficacia_direta,
            "confirmar_endereco": self.eficacia_endereco,
            "cobrar_transportadora": self.eficacia_indireta,
            "avisar_cliente": self.eficacia_indireta,
            "lembrar_pagamento": self.eficacia_indireta,
            "encerrar_alarme_falso": 0.0,
        }[acao]


PADRAO = Premissas()


@dataclass(frozen=True)
class Cenario:
    nome: str
    descricao: str
    premissas: Premissas


CENARIOS = [
    Cenario("Premissas padrão", "Os valores usados em toda a solução.", PADRAO),
    Cenario(
        "Pessimista",
        "Tratativas que funcionam menos (60%, 30% e 15%) e recompra sem valor. "
        "A desistência sem tratativa fica em 40%.",
        Premissas(
            recompras_por_cliente=0.0,
            eficacia_direta=0.60,
            eficacia_endereco=0.30,
            eficacia_indireta=0.15,
        ),
    ),
    Cenario(
        "Otimista",
        "Mais desistências sem tratativa (60%), tratativas que funcionam mais "
        "(95%, 70% e 50%) e duas recompras por cliente mantido.",
        Premissas(
            chance_desistencia=0.60,
            recompras_por_cliente=2.0,
            eficacia_direta=0.95,
            eficacia_endereco=0.70,
            eficacia_indireta=0.50,
        ),
    ),
    Cenario(
        "Menos desistências",
        "Só 20% dos clientes desistem sem tratativa, e o resto é igual ao padrão.",
        Premissas(chance_desistencia=0.20),
    ),
    Cenario(
        "Sem recompra",
        "Igual ao padrão, mas sem contar a perda de recompra.",
        Premissas(recompras_por_cliente=0.0),
    ),
    Cenario(
        "Mesma eficácia para tudo",
        "Toda tratativa funciona em 50% dos casos, seja qual for a ação.",
        Premissas(eficacia_direta=0.50, eficacia_endereco=0.50, eficacia_indireta=0.50),
    ),
]


def _item(codigo: str, rotulo: str, valor: str, fonte: str, justificativa: str) -> dict[str, str]:
    return {
        "codigo": codigo,
        "rotulo": rotulo,
        "valor": valor,
        "fonte": fonte,
        "justificativa": justificativa,
    }


def listar(p: Premissas = PADRAO) -> list[dict[str, str]]:
    return [
        _item(
            "capacidade", "Capacidade do time", f"{CAPACIDADE_DIA} tratativas por dia", "desafio",
            "Vale igual para a nossa fila e para a ordem de chegada.",
        ),
        _item(
            "tempo_tratativa", "Tempo de uma tratativa", f"{MINUTOS_POR_TRATATIVA} minutos", "desafio",
            "Média do time. É o tempo usado na conta dos minutos por tratativa.",
        ),
        _item(
            "cmv", "Custo da mercadoria", f"{CMV:.0%} do valor do pedido", "desafio",
            "Entra no custo do reenvio e na margem de uma venda.",
        ),
        _item(
            "custo_reenvio", "Custo de reenvio", "Custo da mercadoria + frete médio da rota", "desafio",
            "Refazer uma personalização custa o mesmo.",
        ),
        _item(
            "custo_reembolso", "Custo de reembolso", "Valor pago pelo cliente", "desafio",
            "É o valor cheio, sem descontar a mercadoria que possa voltar.",
        ),
        _item(
            "custo_contato", "Contato de atendimento", "R$ 9,00", "desafio",
            "Entra na perda, quando o cliente precisaria pedir reembolso ou reenvio, e no custo de avisar, "
            "confirmar o endereço ou lembrar do pagamento.",
        ),
        _item(
            "cancelamento_atraso", "Cancelamento por atraso",
            "4% de 1 a 2 dias úteis, 10% de 3 a 5, 22% de 6 a 10 e 40% acima de 10", "desafio",
            "Aplicada só a atraso na entrega e rastreio parado, em pedidos que ainda não chegaram.",
        ),
        _item(
            "chance_recompra", "Chance de recompra",
            "70% para clientes acima de R$ 1.500 de receita e 28% para os demais", "desafio",
            "Cai pela metade quando a exceção é mal resolvida.",
        ),
        _item(
            "chance_desistencia", "Desistência sem tratativa, fora dos atrasos",
            f"{p.chance_desistencia:.0%} dos casos", "nossa",
            "O desafio só traz a chance para atrasos. Usamos o valor da maior faixa, porque sem "
            "tratativa esses problemas não se resolvem sozinhos. Conta como reembolso ou, em "
            "pagamento pendente, como venda perdida.",
        ),
        _item(
            "reenvio_sem_tratativa", "Reenvio para quem não desiste",
            f"{1 - p.chance_desistencia:.0%} dos casos", "nossa",
            "Em extravio, devolução, avaria, vazamento, item faltante e falha de personalização, quem "
            "não pede reembolso exige o produto. Cada pedido tem reembolso ou reenvio, nunca os dois.",
        ),
        _item(
            "entregue_com_atraso", "Atraso em pedido já entregue", "Sem cancelamento", "nossa",
            "O cliente já recebeu o produto. Resta a perda de recompra.",
        ),
        _item(
            "valor_recompra", "Valor de uma recompra",
            f"{p.recompras_por_cliente:g} pedido no ticket médio do cliente, menos mercadoria e frete", "nossa",
            "Contamos a margem, não a receita, e uma só recompra em 12 meses. Se o cliente tem várias "
            "exceções, a perda é dividida entre elas.",
        ),
        _item(
            "valor_item", "Valor do item com problema", "Valor do pedido ÷ itens, contando o brinde", "nossa",
            "Em item faltante e vazamento, os dados não dizem quantos itens foram atingidos. "
            "Consideramos um só, e não o pedido inteiro.",
        ),
        _item(
            "perda_pagamento", "Perda em pagamento pendente", "Valor do pedido menos mercadoria e frete", "nossa",
            "Consideramos que o dinheiro não entrou. Não há reembolso: a perda é a margem da venda.",
        ),
        _item(
            "provavel_extravio", "Provável extravio",
            "Mais de 10 dias úteis de atraso, sem entrega", "nossa",
            "Nesses atrasos, reenviar passa a ser uma opção além de cobrar a transportadora. O risco "
            "continua o da tabela do desafio.",
        ),
        _item(
            "custo_na_falha", "Custo da ação quando ela não funciona", "Pago do mesmo jeito", "nossa",
            "Recuperável = eficácia × valor em risco − custo da ação. Pode dar negativo.",
        ),
        _item(
            "eficacia_direta", "Reenviar, refazer ou reembolsar",
            f"Funciona em {p.eficacia_direta:.0%} dos casos", "nossa",
            "A solução depende só da empresa. Nos demais casos, a perda prevista continua igual.",
        ),
        _item(
            "eficacia_endereco", "Confirmar o endereço",
            f"Funciona em {p.eficacia_endereco:.0%} dos casos", "nossa",
            "Depende de o cliente responder.",
        ),
        _item(
            "eficacia_indireta", "Cobrar a transportadora, avisar ou lembrar",
            f"Funciona em {p.eficacia_indireta:.0%} dos casos", "nossa",
            "O resultado depende da transportadora ou da reação do cliente.",
        ),
        _item(
            "custo_tratativa", "Tempo do time", "Não descontado", "nossa",
            f"Toda tratativa do time ocupa os mesmos {MINUTOS_POR_TRATATIVA} minutos. Descontar esse custo "
            "reduziria os dois lados da comparação por igual.",
        ),
        _item(
            "envio_escopo", "O que sai sozinho",
            "Cobrar a transportadora, confirmar o endereço, avisar o cliente e lembrar do pagamento", "nossa",
            "Só ações que não precisam de aprovação e têm valor a recuperar. É regra no código, sem IA, e "
            "o envio é simulado: nenhuma mensagem sai.",
        ),
        _item(
            "envio_para_pessoa", "Envio automático: o que vai para uma pessoa",
            "Pedido que já está esperando o destinatário", "nossa",
            "Cobrança de pedido aguardando a transportadora e mensagem de pedido aguardando o cliente: "
            "repetir não resolve.",
        ),
        _item(
            "envio_tempo", "Tempo do time no envio automático", "Não gasta tempo do time", "nossa",
            f"O time continua com {CAPACIDADE_DIA} tratativas por dia para o resto. Ler as respostas de "
            "clientes e transportadoras não está na conta.",
        ),
        _item(
            "envio_eficacia", "Eficácia do envio automático",
            f"A mesma da tratativa feita pelo time: {p.eficacia_indireta:.0%} em cobrança, aviso e lembrete "
            f"e {p.eficacia_endereco:.0%} no endereço",
            "nossa",
            "A mensagem pede o mesmo que o time pediria.",
        ),
        _item(
            "valor_no_tempo", "Valor recuperável ao longo dos dias", "Não muda com a espera", "nossa",
            "Tudo é calculado com a situação de 30/09/2026, embora os atrasos piorem com a espera.",
        ),
    ]
