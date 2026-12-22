"""Todos os números que entram na conta. Os do desafio ficam em constantes; os nossos,
em `Premissas`, para os cenários poderem trocá-los."""

from dataclasses import dataclass

from services.regras import Regras, carregar_regras
from utils.formato import reais

# Nossa: os modelos de IA. Preços públicos consultados em 17 e 19/12/2026, em US$ por milhão de
# tokens (entrada, saída). Modelo fora da lista conta caro, para o teto de gasto não furar.
PRECOS_POR_MILHAO = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.00, 10.00)}
PRECO_DE_MODELO_DESCONHECIDO = (15.00, 75.00)
TETOS_COMPARADOS = (5_000.0, 10_000.0, 20_000.0)  # na aba Resultados, em R$ por dia
TETO_ANTHROPIC_USD = 3.00  # por execução de um script; ANTHROPIC_TETO_USD troca
# A análise ao vivo, no site: o link é público, e cada clique gasta.
TETO_AO_VIVO_USD = 0.05  # por clique
AO_VIVO_POR_DIA = 20  # cada clique também faz duas operações no Blob, que o plano grátis limita por mês
AO_VIVO_POR_VISITANTE = 5  # por dia
# Plano grátis do Groq. A aplicação conta o que usou no dia e para antes de ele recusar.
COTA_DO_GROQ = {"chamadas_por_dia": 1000, "tokens_por_dia": 200_000, "tokens_por_minuto": 8000}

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
# status, o agente não manda outra mensagem: só acompanha.
STATUS_DE_ESPERA = {
    "cobrar_transportadora": "aguardando_transportadora",
    "confirmar_endereco": "aguardando_cliente",
    "avisar_cliente": "aguardando_cliente",
    "lembrar_pagamento": "aguardando_cliente",
}

# Nossa: reserva para atrasos longos. A fila é por valor, e sem a reserva os muito atrasados e de
# pouco valor ficariam para o fim. O limite de dias é a última faixa da tabela do desafio.
RESERVA_ATRASO_VAGAS = 30  # das tratativas do time em cada dia
RESERVA_ATRASO_ACIMA_DE = 10  # dias úteis de atraso
# Nossa: o plano do dia que a IA monta precisa recuperar ao menos esta parte do que a ordem padrão recuperaria.
PISO_DO_PLANO = 0.90

# Nossa: a chance de o mesmo problema se repetir num reenvio sem cuidado. Os dados não trazem isso, então o placar
# (`services.placar`) mostra todas as faixas. Não entra em nenhum outro número.
CHANCES_DE_REPETIR = (0.0, 0.10, 0.30, 0.50)

# Nossa: acompanhamento simulado dos casos. Prazos em dias úteis.
PRAZO_E_MENSAGENS = {  # tipo do caso: (prazo da resposta, mensagens antes de desistir de esperar)
    "transportadora": (1, 2),
    "endereco": (2, 2),
    "sem_estoque": (2, 2),
    "atraso_entregue": (2, 1),
    "pagamento": (2, 1),
}
MENSAGENS_POR_CASO = 4
DIAS_ATE_RESPOSTA = 1
DIAS_ATE_ENTREGA = 3  # depois de uma previsão ou de um endereço repassado
CHANCE_DE_ENTREGA = 0.85
DIAS_SIMULADOS = 10
SEMENTE_DA_SIMULACAO = 2026
# Peso de cada resposta simulada, em %. Não entra em nenhum valor em reais.
PESOS_DAS_RESPOSTAS = {
    "endereco": {"endereco_completo": 50, "falta_dado": 15, "quer_cancelar": 5, "ameaca": 5, "silencio": 25},
    "pagamento": {"ja_pagou": 20, "vai_pagar": 20, "desistiu": 15, "silencio": 45},
    "sem_estoque": {
        "quer_esperar": 20, "quer_outro": 25, "quer_cancelar": 20, "pergunta_prazo": 10,
        "teste_de_injecao": 0, "silencio": 25,
    },
    "atraso_entregue": {"tudo_certo": 40, "produto_com_problema": 10, "reclamacao": 10, "silencio": 40},
    "transportadora": {
        "nova_previsao": 45, "ja_entregue": 15, "extraviado": 10, "problema_no_endereco": 5,
        "resposta_vaga": 10, "silencio": 15,
    },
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


def listar(p: Premissas = PADRAO, regras: Regras | None = None) -> list[dict[str, str]]:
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
            "reserva_atraso_vagas", "Vagas reservadas para atrasos longos",
            f"Até {RESERVA_ATRASO_VAGAS} das {CAPACIDADE_DIA} tratativas do time em cada dia", "nossa",
            "Só por valor, pedidos muito atrasados e de pouco valor ficariam para o fim. O maior atraso vem "
            "primeiro, mesmo sem valor a recuperar, e a vaga que sobra volta para a fila por valor.",
        ),
        _item(
            "reserva_atraso_dias", "Quem entra na reserva",
            f"Mais de {RESERVA_ATRASO_ACIMA_DE} dias úteis de atraso, sem entrega", "nossa",
            "É a última faixa da tabela do desafio. Ficam fora o pagamento pendente (o cliente não pagou, "
            "então não está esperando), os alarmes falsos e o que o agente faz ou acompanha. O atraso é o de "
            "30/09/2026.",
        ),
        _item(
            "plano_do_dia", "Piso do plano do agente",
            f"Ao menos {PISO_DO_PLANO:.0%} do que a ordem padrão recuperaria no dia", "nossa",
            "O agente reparte entre os tipos de problema as vagas que não são da reserva. Abaixo do piso, o plano "
            "é recusado e vale a ordem padrão.",
        ),
        _item(
            "chance_de_repetir", "Chance de o mesmo problema se repetir no reenvio",
            "Comparada em " + ", ".join(f"{c:.0%}" for c in CHANCES_DE_REPETIR), "nossa",
            "Os dados não trazem isso. Só vale para quem reenvia pela mesma transportadora, impressora, lote ou "
            "conferência que causou o problema, e só entra na comparação da aba Política da IA.",
        ),
        _item(
            "envio_escopo", "Mensagens que saem sozinhas",
            "Cobrar a transportadora, confirmar o endereço, avisar o cliente e lembrar do pagamento", "nossa",
            "Ações que não gastam dinheiro além do contato. A regra no código diz o que pode sair; a IA decide "
            "cada caso e escreve o e-mail, ou passa para uma pessoa, quando o script do agente roda. As "
            "contagens e os valores são o que a regra libera, não o que a IA já fez. O envio é simulado.",
        ),
        _item(
            "envio_para_pessoa", "Quem já esperava resposta",
            "O agente acompanha, sem mandar outra mensagem hoje", "nossa",
            "Vale para pedido aguardando o cliente ou a transportadora. Não ocupa vaga do time. O valor "
            "recuperável desses casos fica fora da conta com automação, porque nada é feito por eles hoje.",
        ),
        _item(
            "envio_tempo", "Tempo do time no envio automático", "Não gasta tempo do time", "nossa",
            f"Enquanto o agente conduz o caso. O time continua com {CAPACIDADE_DIA} tratativas por dia para "
            "o que precisa de pessoa. Ler as respostas de clientes e transportadoras não está na conta.",
        ),
        _item(
            "envio_eficacia", "Eficácia do envio automático",
            f"A mesma da tratativa feita pelo time: {p.eficacia_indireta:.0%} em cobrança, aviso e lembrete "
            f"e {p.eficacia_endereco:.0%} no endereço",
            "nossa",
            "A mensagem pede o mesmo que o time pediria.",
        ),
        _item(
            "volta_para_fila", "Caso acompanhado que passa a precisar de uma pessoa",
            "Volta para a fila do time no mesmo dia, na mesma ordem de prioridade", "nossa",
            "Depois de uma resposta ou do prazo vencido. Disputa as vagas do dia: primeiro a reserva de "
            "atrasos longos, depois o maior valor recuperável.",
        ),
        *_das_regras(regras or carregar_regras()),
        *_do_acompanhamento(),
        *_dos_modelos(),
        _item(
            "valor_no_tempo", "Valor recuperável ao longo dos dias",
            "Na corrida até zerar, cai com a espera nos atrasos sem entrega", "nossa",
            "A chance de cancelar sobe pela tabela do desafio até o dia do tratamento, e a diferença sobre o "
            "valor do pedido sai do recuperável, sem passar do que o caso recuperaria. Os outros tipos não têm "
            "tabela e não mudam. O resto do site usa a situação de 30/09/2026.",
        ),
    ]


def _das_regras(regras: Regras) -> list[dict[str, str]]:
    """O que o agente faz sozinho. Os valores vêm da tabela "Limites" de agente/docs/regras-do-agente.md."""
    if regras.problema:
        return [
            _item(
                "regras_indisponiveis", "Regras do agente", "Não foram lidas", "nossa",
                f"Nada que gaste dinheiro sai sem aprovação até o arquivo ser corrigido: {regras.problema}.",
            )
        ]
    lotes = ", ".join(f"{sku} lote {lote}" for sku, lote in sorted(regras.lotes_bloqueados))
    return [
        _item(
            "limite_por_acao", "Automático: limite por reenvio ou refação", reais(regras.limite_por_acao),
            "nossa", "Só reenviar e refazer, com valor a recuperar. O que custa mais pede aprovação.",
        ),
        _item(
            "teto_por_dia", "Automático: teto por dia", reais(regras.teto_por_dia), "nossa",
            "Primeiro o que mais recupera; o que não cabe vai para o time. O dia é o dos dados, 30/09/2026. É um valor "
            "alto, para limpar uma fila acumulada: a aba Resultados compara com limites menores.",
        ),
        _item(
            "lote_bloqueado", "Vazamento que não é reenviado sozinho", lotes, "nossa",
            "Para não mandar outra unidade do mesmo lote.",
        ),
        _item(
            "impressora_com_falha", "Refação em outra impressora",
            f"Falhas da {regras.impressora_com_falha}", "nossa",
            "Não bloqueia a refação: fica registrado que a peça sai de outra impressora.",
        ),
        _item(
            "reembolso", "Reembolso",
            f"Sai sozinho até {reais(regras.limite_reembolso)}, se a IA escolher; acima disso, uma pessoa",
            "nossa",
            "Pedido do dono do projeto.",
        ),
        _item(
            "valor_em_risco_para_pessoa", "Análise da IA: caso que vai para uma pessoa",
            f"Valor em risco acima de {reais(regras.limite_valor_em_risco)}", "nossa",
            "Pedido do dono do projeto. É a perda esperada se ninguém tratar, não o valor pago.",
        ),
        _item(
            "travas_da_ia", "Análise da IA: o que também vai para uma pessoa",
            "Confiança baixa, caso que a IA preferiu passar, resposta reprovada duas vezes ou menção a Procon, "
            "Reclame Aqui ou advogado", "nossa",
            "Quando a IA não tem certeza ou o código não aceita o que ela escreveu, ninguém executa sem olhar.",
        ),
        _item(
            "evidencia", "O que basta como prova",
            "O problema registrado no pedido, ou o extravio confirmado pela transportadora", "nossa",
            "Só atraso ou rastreio parado não basta. Os dados não dizem quem registrou nem se há foto.",
        ),
        _item(
            "em_analise", "Pedido em análise", "Reenvio, refação e reembolso ficam com a pessoa", "nossa",
            "Alguém já está cuidando do caso.",
        ),
        _item(
            "um_reenvio", "Reenvios automáticos por pedido", "No máximo um", "nossa",
            "Um segundo extravio vai para uma pessoa, para não gastar duas vezes no mesmo pedido.",
        ),
        _item(
            "valor_extravio_confirmado", "Valor do reenvio depois do extravio confirmado",
            "O mesmo de um pedido extraviado", "nossa",
            "Confirmado o extravio, o pedido deixa de ser só um atraso.",
        ),
        _item(
            "sem_compensar", "Quando a mensagem custa mais do que salva",
            "Falta de estoque e endereço errado enviam; lembrete de pagamento e aviso de atraso já entregue "
            "não enviam", "nossa",
            "Sem o aviso, o pedido não chega. Com atraso longo e sem entrega, o caso continua com o time.",
        ),
    ]


def _dos_modelos() -> list[dict[str, str]]:
    cota = COTA_DO_GROQ
    return [
        _item(
            "cota_do_groq", "Modelo de IA: cota grátis do Groq",
            f"{cota['chamadas_por_dia']} chamadas e {cota['tokens_por_dia']:,} tokens por dia, "
            f"{cota['tokens_por_minuto']:,} tokens por minuto".replace(",000", " mil"),
            "nossa",
            "É o que se usa primeiro. Acabada a cota do dia, os scripts passam para o Claude, se houver chave.",
        ),
        _item(
            "teto_do_claude", "Modelo de IA: teto de gasto no Claude",
            f"US$ {TETO_ANTHROPIC_USD:.2f} por execução de um script", "nossa",
            "Calculado pelo uso que a API devolve. Nenhum valor em reais do site depende disso.",
        ),
        _item(
            "analise_ao_vivo", "Modelo de IA: análises ao vivo no site",
            f"{AO_VIVO_POR_DIA} por dia, até {AO_VIVO_POR_VISITANTE} por visitante", "nossa",
            "O link é público e cada análise gasta. Ela não muda a fila nem os totais: quem grava é a rodada diária.",
        ),
    ]


NOMES_DOS_CASOS = {
    "transportadora": "Transportadora",
    "endereco": "Endereço",
    "sem_estoque": "Falta de estoque",
    "atraso_entregue": "Atraso já entregue",
    "pagamento": "Pagamento",
}


def _do_acompanhamento() -> list[dict[str, str]]:
    prazos = "; ".join(
        f"{NOMES_DOS_CASOS[tipo]}: {prazo} {'dia útil' if prazo == 1 else 'dias úteis'} e "
        f"{mensagens} {'mensagem' if mensagens == 1 else 'mensagens'}"
        for tipo, (prazo, mensagens) in PRAZO_E_MENSAGENS.items()
    )
    silencios = "; ".join(
        f"{NOMES_DOS_CASOS[tipo]}: {respostas['silencio']}%" for tipo, respostas in PESOS_DAS_RESPOSTAS.items()
    )
    return [
        _item(
            "acompanhamento_prazos", "Acompanhamento: prazo de resposta e mensagens", prazos, "nossa",
            "Sem resposta no prazo, o código manda de novo ou encerra a espera: passa para uma pessoa, "
            "propõe reenvio (transportadora com mais de 10 dias úteis de atraso) ou encerra como sem "
            "resposta ou não pago.",
        ),
        _item(
            "acompanhamento_politica", "Acompanhamento: quem decide o passo",
            "O código, pela leitura da IA. Carga extraviada reenvia sozinho se passar nas regras, senão pede "
            "aprovação; pedido de cancelamento e transportadora muda com atraso longo sempre pedem", "nossa",
            "A IA diz o que a resposta quer dizer. Leitura fora da tabela ou com confiança baixa vai para uma pessoa.",
        ),
        _item(
            "acompanhamento_limite", "Acompanhamento: limite de mensagens",
            f"No máximo {MENSAGENS_POR_CASO} por caso", "nossa",
            "Depois disso o caso vai para uma pessoa.",
        ),
        _item(
            "acompanhamento_respostas", "Acompanhamento: respostas simuladas",
            f"Sorteadas de um catálogo nosso. Sem resposta em: {silencios}", "nossa",
            f"Não há canal real de resposta. Quando há resposta, ela chega em {DIAS_ATE_RESPOSTA} dia útil. "
            "Os pesos são inventados e não entram em nenhum valor em reais.",
        ),
        _item(
            "acompanhamento_entrega", "Acompanhamento: entrega simulada",
            f"{CHANCE_DE_ENTREGA:.0%} chegam, {DIAS_ATE_ENTREGA} dias úteis depois da previsão ou do "
            "endereço corrigido", "nossa",
            "Quando a entrega falha, a transportadora é cobrada de novo.",
        ),
        _item(
            "acompanhamento_inicio", "Acompanhamento: quem já esperava resposta",
            "Uma mensagem feita, com o prazo vencendo no primeiro dia", "nossa",
            "Os dados não dizem quando a mensagem saiu.",
        ),
        _item(
            "acompanhamento_periodo", "Acompanhamento: período simulado",
            f"{DIAS_SIMULADOS} dias úteis depois de 30/09/2026", "nossa",
            "As aprovações não são simuladas: o que depende delas continua esperando. O reenvio sem "
            "aprovação também é simulado.",
        ),
    ]
