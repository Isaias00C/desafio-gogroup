// Tipos das respostas da API. O combinado com o back está em docs/api.md.

export type Origem = 'regra' | 'ia'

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
  }
  /** Primeiro dia com o envio automático (simulado). `hoje` e `faixa_hoje` são sem ele. */
  envio_automatico: {
    enviados: number
    para_pessoa: number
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
  }
}

export type Excecao = {
  order_id: string
  /** Nula nos alarmes falsos, que são encerrados em lote. */
  posicao: number | null
  tratar_hoje: boolean
  marca: string
  produto: string
  valor: number
  tipo: string
  status: string
  transportadora: string | null
  uf: string
  cidade: string
  data_abertura: string
  dias_atraso: number
  alarme_falso: boolean
  valor_em_risco: number
  valor_recuperavel: number
  custo_acao: number
  causa_provavel: { codigo: string; titulo: string } | null
  decisao: string
  origem: Origem
  requer_aprovacao: boolean
  motivo: string
  /** A mensagem saiu sozinha, por regra. O envio é simulado. */
  envio_automatico: boolean
  /** Por que a mensagem não saiu sozinha. */
  para_pessoa_motivo: string | null
}

export type ListaExcecoes = {
  total: number
  pagina: number
  por_pagina: number
  itens: Excecao[]
}

export type DetalheExcecao = Excecao & {
  data_pedido: string
  data_prometida_sistema: string
  data_prometida_correta: string
  data_entrega: string | null
  qtd_itens: number
  brinde: boolean
  cd: string
  turno: string
  maquina: string | null
  lote: string | null
  cliente: { n_pedidos: number; receita_acumulada: number; alto_valor: boolean }
  composicao_risco: { codigo: string; rotulo: string; valor: number }[]
  alerta: string | null
  opcoes: Opcao[]
  investigacao: Investigacao | null
  envio: { destinatario: Destinatario; assunto: string; texto: string } | null
}

export type SituacaoEnvio = 'enviado' | 'pessoa'
export type Destinatario = 'cliente' | 'transportadora'
export type FaixaAtraso = 'sem_atraso' | 'de_1_a_2' | 'de_3_a_5' | 'de_6_a_10' | 'mais_de_10'
type Contagem<C extends string = string> = { codigo: C; rotulo: string; quantidade: number }

export type Envio = {
  order_id: string
  posicao: number | null
  marca: string
  transportadora: string | null
  uf: string
  cidade: string
  status: string
  tipo: string
  tipo_rotulo: string
  acao: string
  acao_rotulo: string
  destinatario: Destinatario
  dias_atraso: number
  faixa_atraso: FaixaAtraso
  valor_recuperavel: number
  situacao: SituacaoEnvio
  motivo: string | null
  assunto: string | null
  texto: string | null
}

export type Envios = {
  /** Total da situação pedida. Os três números seguintes são gerais. */
  total: number
  pagina: number
  por_pagina: number
  enviados: number
  para_pessoa: number
  recuperavel_enviados: number
  /** Da situação pedida, sem os filtros de faixa e de ação. */
  por_faixa: Contagem<FaixaAtraso>[]
  por_acao: Contagem[]
  itens: Envio[]
}

export type Opcao = {
  codigo: string
  rotulo: string
  custo: number
  valor_recuperavel: number
  requer_aprovacao: boolean
}

/** Resposta do agente de IA. Os textos vêm do modelo: mostrar sempre como texto puro. */
export type Investigacao = {
  order_id: string
  modelo: string
  gerado_em: string
  do_cache: boolean
  origem: 'ia'
  decisao: string
  rotulo: string
  requer_aprovacao: boolean
  custo: number
  valor_recuperavel: number
  decisao_regra: string
  concorda_com_regra: boolean
  confianca: 'alta' | 'media' | 'baixa'
  diagnostico: string
  evidencias: string[]
  justificativa: string
  mensagem: { destinatario: 'cliente' | 'transportadora' | 'cd'; assunto: string; texto: string }
  passos: { ferramenta: string; resumo: string }[]
}

export type GrupoFiltro = 'tipo' | 'status' | 'marca' | 'transportadora' | 'uf' | 'decisao'
export type OpcaoFiltro = { codigo: string; rotulo: string; quantidade: number }
export type Filtros = Record<GrupoFiltro, OpcaoFiltro[]>

export type Decisoes = {
  por_decisao: {
    codigo: string
    rotulo: string
    requer_aprovacao: boolean
    quantidade: number
    valor_em_risco: number
    valor_recuperavel: number
  }[]
  por_tipo: {
    tipo: string
    rotulo: string
    decisoes: { codigo: string; quantidade: number }[]
  }[]
  aprovacao: { automatica: number; requer_aprovacao: number }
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
