export type Serie = { rotulo: string; cor: string }

// A cor acompanha o assunto em todas as abas: azul é o que se recupera, laranja é o que está em risco.
export const EM_RISCO: Serie = { rotulo: 'Em risco', cor: 'var(--risco)' }
export const RECUPERAVEL: Serie = { rotulo: 'Recuperável', cor: 'var(--recuperavel)' }
export const QUANTIDADE: Serie = { rotulo: 'Pedidos', cor: 'var(--quantidade)' }
export const FILAS: [Serie, Serie] = [
  { rotulo: 'Nossa fila', cor: 'var(--recuperavel)' },
  { rotulo: 'Ordem de chegada', cor: 'var(--neutra)' },
]
