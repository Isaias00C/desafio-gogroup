import type { GrupoFiltro } from '../tipos.ts'
import { mudarUrl } from '../url.ts'

export const GRUPOS_FILTRO: { id: GrupoFiltro; rotulo: string; todos: string }[] = [
  { id: 'tipo', rotulo: 'Exceção', todos: 'Todas' },
  { id: 'decisao', rotulo: 'Decisão', todos: 'Todas' },
  { id: 'status', rotulo: 'Situação', todos: 'Todas' },
  { id: 'transportadora', rotulo: 'Transportadora', todos: 'Todas' },
  { id: 'uf', rotulo: 'Estado', todos: 'Todos' },
  { id: 'marca', rotulo: 'Marca', todos: 'Todas' },
]

/** A aba abre nos pedidos de hoje. `?ver=todos` mostra todos os casos. */
export const verTodos = (parametros: URLSearchParams) => parametros.get('ver') === 'todos'

export const TAMANHOS = [25, 50, 100]

export type Direcao = 'asc' | 'desc'

/** Campos de ordenação e a direção mais útil no primeiro clique. */
export const ORDENS = {
  posicao: { rotulo: 'Posição na fila', direcao: 'asc' },
  valor_recuperavel: { rotulo: 'Valor recuperável', direcao: 'desc' },
  valor_em_risco: { rotulo: 'Valor em risco', direcao: 'desc' },
  valor: { rotulo: 'Valor do pedido', direcao: 'desc' },
  dias_atraso: { rotulo: 'Dias de atraso', direcao: 'desc' },
  data_abertura: { rotulo: 'Data de abertura', direcao: 'asc' },
} as const satisfies Record<string, { rotulo: string; direcao: Direcao }>

export type CampoOrdem = keyof typeof ORDENS

export function lerOrdem(parametros: URLSearchParams): { campo: CampoOrdem; direcao: Direcao } {
  const pedido = parametros.get('ordenar') ?? ''
  const campo = Object.hasOwn(ORDENS, pedido) ? (pedido as CampoOrdem) : 'posicao'
  const direcao = parametros.get('direcao')
  return { campo, direcao: direcao === 'asc' || direcao === 'desc' ? direcao : ORDENS[campo].direcao }
}

export function ordenarPor(campo: CampoOrdem, direcao: Direcao = ORDENS[campo].direcao) {
  mudarUrl({
    pagina: null,
    ordenar: campo === 'posicao' ? null : campo,
    direcao: direcao === ORDENS[campo].direcao ? null : direcao,
  })
}

const FILTROS_URL = ['busca', ...GRUPOS_FILTRO.map((g) => g.id)]

export const temFiltro = (parametros: URLSearchParams) => FILTROS_URL.some((nome) => parametros.get(nome))

export const limparFiltros = () =>
  mudarUrl({ pagina: null, ...Object.fromEntries(FILTROS_URL.map((nome) => [nome, null])) })
