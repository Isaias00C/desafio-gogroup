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

/** O que o agente de IA já executou num caso. */
export type Execucao = {
  resultado: 'enviado' | 'passou_para_pessoa'
  /** Instante no formato ISO. */
  feito_em: string
  envio: 'simulado' | 'teste' | null
  destinatario: 'cliente' | 'transportadora' | 'cd' | null
  assunto: string | null
  texto: string | null
  motivo: string | null
}

export type Confianca = 'alta' | 'media' | 'baixa'
export type SituacaoAnalise = 'passou' | 'precisa_de_voce'
export type TravaCurta = { codigo: string; rotulo: string }
/** Uma trava do código, com o que foi medido no caso, na unidade da trava. */
export type Trava = TravaCurta & { valor: number | null; limite: number | null }

/**
 * A análise da IA num caso, como vem nas listas. `passou` quer dizer que passou nas travas do código:
 * nada foi enviado. Nas listas, `analise_ia` nula é caso que aguarda o agente.
 */
export type AnaliseResumida = {
  situacao: SituacaoAnalise
  /** De onde veio a decisão: a política do grupo ou uma análise só deste caso. */
  origem?: 'politica' | 'individual'
  confianca: Confianca | null
  feito_em: string
  /** Nulo quando a resposta da IA não passou na conferência. */
  concorda_com_regra: boolean | null
  travas?: TravaCurta[]
}

/** A análise no detalhe de um caso. */
export type AnaliseIA = Omit<AnaliseResumida, 'travas'> & {
  /** Nulos quando a resposta da IA não passou na conferência. */
  acao: string | null
  acao_rotulo: string | null
  concorda_com_regra: boolean | null
  /** O que a regra indica sem a IA. `acao_rotulo` do caso já é a decisão dela. */
  acao_regra_rotulo: string
  diagnostico: string | null
  justificativa: string | null
  /** O esforço que a IA deu ao caso e, em uma frase, por quê. */
  complexidade?: 'simples' | 'media' | 'complexa' | null
  complexidade_motivo?: string | null
  /** O que muda na ação para o problema não se repetir. */
  cuidados?: string[]
  /** Por que a IA preferiu passar o caso. Nulo quando ela decidiu sozinha. */
  motivo_para_pessoa?: string | null
  /** O que ela consultou antes de decidir, além dos fatos do pedido. */
  consultas?: string[]
  travas: Trava[]
  mensagem: MensagemPronta | null
  provedor: string | null
  modelo: string | null
}

/** `POST /api/pendencias/{order_id}/analise`: uma linha por acontecimento, enquanto a IA trabalha. */
export type EventoAoVivo = { evento: 'passo'; texto: string } | { evento: 'erro'; texto: string } | ResultadoAoVivo
export type ResultadoAoVivo = {
  evento: 'resultado'
  analise: AnaliseIA
  /** Se a ação é a mesma da decisão em vigor. Nula quando a conferência recusou a resposta. */
  mesma_acao: boolean | null
  segundos: number
  tokens: number
  custo_usd: number
}

/** `GET /api/analises`: o que a IA analisou. `contagem` e `travas` são do conjunto inteiro. */
export type Analises = {
  total: number
  pagina: number
  por_pagina: number
  contagem: { analisados: number; passou: number; precisa_de_voce: number; pela_politica?: number }
  /** Ausente ou nula: a API não informa quando a IA rodou. */
  ultima_rodada?: { quando: string; analisados_na_rodada: number } | null
  travas: (TravaCurta & { casos: number })[]
  itens: {
    order_id: string
    origem?: 'politica' | 'individual'
    cuidados?: string[]
    acao: string | null
    acao_rotulo: string | null
    situacao: SituacaoAnalise
    /** Como o caso sairia sem uma pessoa. Nulo no que as travas barraram. */
    como: 'mensagem' | 'acompanhamento' | 'registro' | 'reembolso' | 'encerramento' | null
    confianca: Confianca | null
    feito_em: string
    travas: TravaCurta[]
    justificativa: string | null
    mensagem: MensagemPronta | null
  }[]
  /** A hora do item logo antes desta página. Nula na primeira. */
  anterior_em: string | null
}

export type Liberado = {
  order_id: string
  analise_ia?: AnaliseResumida | null
  dia: number
  data: string
  acao: string
  acao_rotulo: string
  outra_impressora: boolean
  /** Ausente ou nula: liberado pela regra e ainda não executado. */
  execucao?: Execucao | null
}

export type Liberados = {
  simulado: boolean
  total: number
  /** Quantos do conjunto filtrado (todas as páginas) a IA já enviou. */
  executados_pela_ia?: number
  /** Quantos da lista inteira têm análise da IA. */
  analisados_ia?: number
  pagina: number
  por_pagina: number
  por_dia: DiaDoTeto[]
  itens: Liberado[]
}

export type TipoPendencia = 'aprovar' | 'assumir'

export type Pendencia = {
  order_id: string
  analise_ia?: AnaliseResumida | null
  tipo: TipoPendencia
  acao: string
  acao_rotulo: string
  motivo: string
  /** Código da regra que manda o caso para uma pessoa. */
  regra: string
  outra_impressora: boolean
  reserva_atraso: boolean
  /** Entrou na lista de hoje pelo plano do agente. */
  do_plano?: boolean
  /** Nula enquanto o agente de investigação não passou pelo pedido. */
  revisao_ia: { concorda: boolean; confianca: 'alta' | 'media' | 'baixa' } | null
  /** O trabalho que o caso dá; os simples vêm antes. Nulo no que a IA ainda não analisou. */
  complexidade?: 'simples' | 'media' | 'complexa' | null
  /** `estimativa`: análise antiga, classificada pelo código. */
  complexidade_origem?: 'ia' | 'estimativa' | null
}

export type Pendencias = {
  total: number
  analisados_ia?: number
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
  /** Se o servidor tem como chamar a IA na hora. */
  pode_analisar?: boolean
  analise_ia?: AnaliseIA | null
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
    n_pedidos: number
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
    /**
     * O agente recusou o caso (`origem: "ia"`) ou a conferência do código barrou o e-mail (`"regra"`).
     * A ação é a que a regra tinha liberado, e a justificativa é o motivo.
     */
    passou_para_pessoa: boolean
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
  analise_ia?: AnaliseResumida | null
  acao: string
  acao_rotulo: string
  estado: Exclude<EstadoCaso, 'aguardando_aprovacao' | 'com_pessoa'>
  situacao_rotulo: string
  /** Nulo quando o agente ainda não deu um passo depois do envio. */
  ultimo_passo_rotulo: string | null
  leitura: Origem
  execucao?: Execucao | null
}

export type CasosAtendidos = {
  total: number
  analisados_ia?: number
  executados_pela_ia?: number
  pagina: number
  por_pagina: number
  itens: CasoAtendido[]
}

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

type Lados = { regra: number; regra_com_cuidados: number }

export type GrupoDaPolitica = {
  codigo: string
  rotulo: string
  casos: number
  valor_em_risco: number
  tem_causa: boolean
  /** Nula: a IA não decidiu este grupo, e os casos dele aguardam. */
  diretriz: {
    acao_rotulo: string
    /** Até este valor pago, reembolsa em vez da ação do grupo. */
    reembolsar_ate: number | null
    reembolsos: number
    cuidados: string[]
    quem: 'agente' | 'pessoa'
    confianca: Confianca
    motivo: string
    mensagens: { acao_rotulo: string; destinatario: string; assunto: string; texto: string }[]
  } | null
  resolvidos?: number
  para_pessoa?: number
  individuais?: number
}

/** `GET /api/politica`: o que a IA decidiu para cada grupo e a comparação com a regra. */
export type Politica = {
  politica: {
    feito_em: string
    modelo: string | null
    provedor: string | null
    simulacoes: number
    custo_usd: number
    diretrizes: number
  } | null
  grupos: GrupoDaPolitica[]
  placar: {
    /** `chance` de 0 a 1: de o mesmo problema se repetir num reenvio sem cuidado. */
    faixas: ({ chance: number; ia: number } & Lados)[]
    ganha_a_partir_de: Record<keyof Lados, number | null>
    sujeitos_a_repetir: { ia: number } & Lados
    acoes_diferentes: number
    com_cuidado: number
    cobertos: number
    total: number
  } | null
}

/** `GET /api/corrida`: os totais de cada dia são acumulados. */
export type Corrida = {
  capacidade_dia: number
  /** Todas as exceções: `casos` mais `encerrados`. */
  total: number
  /** Alarmes falsos que o agente confirmou, fora da fila. */
  encerrados: number
  /** Os que estão na fila. */
  casos: number
  do_agente: number
  do_time: number
  analisados: number
  dias_chegada: number
  dias_agente: number
  atrasos_longos: number
  clientes_alto_valor: number
  /** O mesmo gasto nos dois lados. */
  custo_acoes: number
  lados: Record<
    'chegada' | 'agente',
    {
      horas_time: number
      espera_media_dias: number
      atrasos_longos_dia1: number
      alto_valor_dia1: number
      /** Estimativa; nula sem nenhuma análise para medir. */
      custo_ia_usd: number | null
    }
  >
  /** De 0 a 1, no dia em que cada caso é tratado. */
  chance_media: Record<'chegada' | 'agente', number>
  dias: ({ dia: number } & Record<
    'chegada' | 'agente',
    { tratados: number; recuperado: number; perdido: number; restam: number; em_risco: number }
  >)[]
}

/** `GET /api/limites`: o mesmo dia com outros limites de gasto sem aprovação, do menor para o maior. */
export type Limites = {
  limites: {
    teto_por_dia: number
    /** O que está em uso no site. */
    atual: boolean
    /** Inclui os alarmes falsos encerrados. */
    resolvidos: number
    do_time: number
    dias: number
    horas_time: number
    recuperado_dia1: number
    /** O que sai sem aprovação. */
    gasto: number
  }[]
}

/** Uma das maiores causas que o agente apontou. As contagens são do código; os três textos, da IA. */
export type Causa = {
  codigo: string
  /** O recorte, como "Impressora: IMP-02". */
  titulo: string
  /** O tipo de exceção. */
  excecao: string
  casos: number
  total: number
  percentual: number
  percentual_nos_outros: number
  valor_em_risco: number
  explicacao: string
  acao: string
  responsavel: string
}

export type Causas = {
  /** Até cinco, na ordem que o agente registrou (a primeira é a principal). Vazia enquanto ele não investigou. */
  causas: Causa[]
  resumo: Record<'causas' | 'resto', { quantidade: number; valor_em_risco: number }>
  /** O erro no cálculo da data prometida. Achado e contado pelo código, não pela IA. */
  prazo_errado: {
    pedidos: number
    data_antes_da_correta: number
    atrasos_abertos: number
    alarmes_falsos: number
    entregues_no_prazo: number
    ainda_no_prazo: number
    acao: string
    responsavel: string
  }
  /** Nula enquanto o agente não investigou. */
  investigacao: { feito_em: string; consultas: number } | null
}

/** `GET /api/plano`: como o agente dividiu as vagas do dia. `plano` nulo: vale a ordem padrão. */
export type PlanoDoDia = {
  capacidade_dia: number
  /** Vagas de hoje que a reserva dos atrasos longos usou. */
  reserva_atraso: number
  plano: {
    resumo: string
    feito_em: string
    modelo: string | null
    simulacoes: number
    /** Na ordem de ataque. */
    frentes: { grupo: string; rotulo: string; vagas: number; motivo: string; recuperavel: number }[]
    /** O dia inteiro do time, com a reserva. */
    recuperavel: number
    recuperavel_padrao: number
  } | null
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
