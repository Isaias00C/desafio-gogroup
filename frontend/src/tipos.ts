// Tipos das respostas da API. O combinado com o back está em docs/api.md.

export type Origem = 'regra' | 'ia'
export type FaixaAtraso = 'sem_atraso' | 'de_1_a_2' | 'de_3_a_5' | 'de_6_a_10' | 'mais_de_10'
export type Contagem<C extends string = string> = { codigo: C; rotulo: string; quantidade: number }

export type Resumo = {
  data_referencia: string
  total_excecoes: number
  valor_pago_total: number
  valor_em_risco: number
  valor_recuperavel: number
  capacidade_dia: number
  dias_de_fila: number
  alarmes_falsos: number
  /** Nossa fila de hoje no pior e no melhor cenário. */
  faixa_hoje: { minimo: number; maximo: number }
  hoje: {
    pedidos: number
    recuperavel_nossa_fila: number
    recuperavel_ordem_chegada: number
    ganho: number
    custo_acoes: number
    valor_pago_nossa_fila: number
    valor_pago_ordem_chegada: number
    recuperavel_por_valor_pago: number
    requer_aprovacao: number
    /** Quantos dos de hoje entraram pela reserva para atrasos longos. */
    reserva_atraso: number
    /** Recuperável que se deixa de ter por causa da reserva, sem envio automático. */
    custo_reserva_atraso: number
  }
  /** Primeiro dia com o envio automático (simulado). `hoje` e `faixa_hoje` são sem ele. */
  envio_automatico: {
    enviados: number
    /** Quantos já esperavam resposta: o agente acompanha, e eles não ocupam vaga do time. */
    para_pessoa: number
    /** Recuperável desses casos, fora da conta com automação. */
    recuperavel_em_espera: number
    recuperavel_automatico: number
    recuperavel_time: number
    /** Automáticas mais as do time. */
    recuperavel_hoje: number
    ganho_sobre_sem_envio: number
    tratativas_hoje: number
    requer_aprovacao_time: number
    dias_de_fila: number
    /** Tempo de pessoa, em média. */
    minutos_por_tratativa: number
    /** O custo da reserva para atrasos longos, com envio automático. */
    custo_reserva_atraso: number
    /** Os enviados por faixa de atraso, da menor para a maior. */
    por_faixa: Contagem<FaixaAtraso>[]
    /** Reenvios e refações que couberam no teto de hoje. */
    liberados_hoje: number
    gasto_hoje: number
    recuperavel_liberado_hoje: number
  }
  /** O que as regras fazem com a fila inteira, não só hoje. */
  automacao: {
    regras_ok: boolean
    limite_por_acao: number
    teto_por_dia: number
    liberados: number
    gasto: number
    recuperavel: number
    por_dia: DiaDoTeto[]
    enviados_sem_valor: number
    nao_enviados: number
    outra_impressora: number
    precisam_de_pessoa_antes: number
    precisam_de_pessoa: number
    dias_de_trabalho_antes: number
    dias_de_trabalho: number
    /** Divide `precisam_de_pessoa`, da regra com mais casos para a com menos. */
    por_regra: Contagem[]
  }
}

/** O dia 1 é hoje; o 2, o dia útil seguinte. */
export type DiaDoTeto = { dia: number; data: string; quantidade: number; gasto: number; recuperavel: number }

export type Saude = { status: string; regras: 'ok' | 'invalidas'; aviso?: string }

export type Liberado = {
  order_id: string
  dia: number
  data: string
  acao: string
  acao_rotulo: string
  outra_impressora: boolean
}

export type Liberados = {
  simulado: boolean
  total: number
  pagina: number
  por_pagina: number
  por_dia: DiaDoTeto[]
  itens: Liberado[]
}

export type TipoPendencia = 'aprovar' | 'assumir'

export type Pendencia = {
  order_id: string
  tipo: TipoPendencia
  acao: string
  acao_rotulo: string
  motivo: string
  /** Código da regra que manda o caso para uma pessoa. */
  regra: string
  outra_impressora: boolean
  reserva_atraso: boolean
  /** Nula enquanto o agente de investigação não passou pelo pedido. */
  revisao_ia: { concorda: boolean; confianca: 'alta' | 'media' | 'baixa' } | null
}

export type Pendencias = {
  total: number
  pagina: number
  por_pagina: number
  aprovar: number
  assumir: number
  /** Todas as pendências de hoje, sem o filtro `tipo`. */
  por_regra: Contagem[]
  itens: Pendencia[]
}

/** A mensagem pronta para o cliente, só quando o agente investigou o caso. */
export type MensagemPronta = { destinatario: string; assunto: string; texto: string }

/** O detalhe de um caso da lista de hoje (`/api/pendencias/{order_id}`). Só este traz dado de pedido e de cliente. */
export type DetalheCaso = {
  order_id: string
  tipo: TipoPendencia
  /** A ação da regra, a mesma da lista. */
  acao: string
  acao_rotulo: string
  /** Lugar na nossa fila. */
  posicao: number
  reserva_atraso: boolean
  outra_impressora: boolean
  excecao: {
    tipo: string
    tipo_rotulo: string
    status: string
    status_rotulo: string
    produto: string
    qtd_itens: number
    valor: number
    transportadora: string
    uf: string
    /** AAAA-MM-DD */
    data_prometida: string
    /** Dias úteis. */
    dias_atraso: number
    entregue: boolean
  }
  cliente: {
    customer_id: string
    n_pedidos: number
    receita_acumulada: number
    alto_valor: boolean
    receita_alto_valor: number
    /** Contando esta. */
    excecoes_abertas: number
  }
  /** Chances de 0 a 1. */
  probabilidades: {
    cancelar: number
    cancelar_origem: 'tabela_de_atraso' | 'entregue' | 'premissa'
    recompra: number
    recompra_mal_resolvido: number
    recompra_entra_no_risco: boolean
  }
  risco: {
    cancelamento: number
    reenvio: number
    atendimento: number
    recompra: number
    total: number
    valor_recuperavel: number
  }
  por_que_pessoa: {
    regra: string
    rotulo: string
    motivo: string
    custo_acao: number
    limite_por_acao: number
    teto_por_dia: number
    excecoes_por_cliente: number
  }
  opcoes: { acao: string; rotulo: string; custo: number; valor_recuperavel: number; escolhida: boolean }[]
  outras_excecoes: {
    order_id: string
    tipo: string
    tipo_rotulo: string
    dias_atraso: number
    valor: number
    acao: string
    acao_rotulo: string
    na_lista_de_hoje: boolean
  }[]
  sugestao: {
    /** Pode diferir de `acao` quando a IA discorda da regra. */
    acao: string
    acao_rotulo: string
    justificativa: string
    origem: Origem
    revisao_ia: Pendencia['revisao_ia']
    mensagem: MensagemPronta | null
  }
}

export type EstadoCaso =
  | 'aguardando_resposta'
  | 'aguardando_entrega'
  | 'aguardando_teto'
  | 'aguardando_aprovacao'
  | 'com_pessoa'
  | 'encerrado'

/** Uma exceção que o agente acompanha sozinho (simulado). Situação no último dia simulado. */
export type CasoAtendido = {
  order_id: string
  acao: string
  acao_rotulo: string
  estado: Exclude<EstadoCaso, 'aguardando_aprovacao' | 'com_pessoa'>
  situacao_rotulo: string
  /** Nulo quando o agente ainda não deu um passo depois do envio. */
  ultimo_passo_rotulo: string | null
  leitura: Origem
}

export type CasosAtendidos = { total: number; pagina: number; por_pagina: number; itens: CasoAtendido[] }

export type Acompanhamento = {
  simulado: boolean
  total_casos: number
  teto_por_dia: number
  /** Reenvios que o agente fez depois de a transportadora dar a carga como extraviada. */
  reenvios_sem_aprovacao: { quantidade: number; gasto: number }
  /** `gasto_sem_aprovacao` soma o que saiu no dia, da fila e daqui. Nunca passa do teto. */
  dias: ({
    dia: number
    data: string
    gasto_sem_aprovacao: number
    /** Casos acompanhados que passaram a precisar de uma pessoa no dia. Cada caso volta uma vez só. */
    voltaram_para_fila: number
    /** No começo do dia: o que sobrou mais os que voltaram. */
    fila_do_time: number
    tratados_pelo_time: number
    restam_na_fila: number
  } & Record<EstadoCaso, number>)[]
  /** Os dois totais abaixo são do último dia simulado. */
  encerrados_por_motivo: Contagem[]
  passos_do_agente: Contagem[]
  leituras: { por_ia: number; por_regra: number }
  /** Casos que, no último dia simulado, esperam uma pessoa. Só esta lista é paginada. */
  precisam_de_pessoa: {
    order_id: string
    tipo: TipoPendencia
    acao: string
    acao_rotulo: string
    motivo: string
    regra: string
    /** Dia simulado, o mesmo `dia` de `dias`. */
    desde_dia: number
  }[]
  precisam_de_pessoa_total: { total: number; aprovar: number; assumir: number }
}

export type Pergunta = { pergunta: string; resposta: string }

export type NumerosBriefing = {
  risco: {
    perda_esperada: number
    atrasados_longos: number
    atraso_acima_de: number
    excecoes: number
    capacidade_dia: number
    dias_de_fila: number
    gargalos: { titulo: string; casos: number; total: number; valor_em_risco: number }[]
  }
  fazer: { hoje: number; aprovar: number; assumir: number; atrasos_longos: number }
  feito: {
    mensagens: number
    /** Os de hoje. */
    liberados: number
    gasto_liberado: number
    acompanhados: number
    dias: number
    resolvidos: number
    com_pessoa: number
    aguardando_aprovacao: number
  }
}

export type Briefing = {
  gerado_em: string
  data_referencia: string
  origem_dados: string
  qualidade: string[]
  autor: Origem
  numeros: NumerosBriefing
  gestao: Pergunta[]
  operador: Pergunta[]
}

export type Decisoes = {
  por_decisao: {
    codigo: string
    rotulo: string
    requer_aprovacao: boolean
    quantidade: number
    /** Quantos daquela ação foram liberados pela regra. */
    sem_aprovacao: number
    valor_em_risco: number
    valor_recuperavel: number
  }[]
  por_tipo: {
    tipo: string
    rotulo: string
    decisoes: { codigo: string; quantidade: number }[]
  }[]
  aprovacao: { automatica: number; requer_aprovacao: number; liberada_pela_regra: number }
  origem: Record<Origem, number>
}

export type PontoCurva = {
  dia: number
  pedidos: number
  nossa_fila: number
  ordem_chegada: number
  nossa_fila_com_envio: number
}

type Resultado = { tratativas: number; recuperavel: number }

export type Impacto = {
  comparacao: { ordem: 'chegada' | 'nossa'; rotulo: string; sem_envio: Resultado; com_envio: Resultado }[]
  curva: PontoCurva[]
  hoje_por_tipo: { tipo: string; rotulo: string; nossa_fila: number; ordem_chegada: number }[]
  cenarios: {
    nome: string
    descricao: string
    nossa_fila: number
    ordem_chegada: number
    ganho: number
    nossa_fila_com_envio: number
    ordem_chegada_com_envio: number
  }[]
}

export type Causa = {
  codigo: string
  titulo: string
  excecao: string
  casos: number
  total: number
  percentual: number
  valor_em_risco: number
  tratamento: 'processo' | 'caso_a_caso'
  acao: string
  responsavel: string
}

export type Causas = {
  causas: Causa[]
  resumo: Record<Causa['tratamento'], { quantidade: number; valor_em_risco: number }>
}

export type Premissas = {
  premissas: {
    codigo: string
    rotulo: string
    valor: string
    fonte: 'desafio' | 'nossa'
    justificativa: string
  }[]
}
