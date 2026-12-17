export type Serie = { rotulo: string; cor: string; tracejada?: boolean }

// A cor acompanha o assunto em todas as abas: azul é o que se recupera, laranja é o que está em risco.
export const EM_RISCO: Serie = { rotulo: 'Em risco', cor: 'var(--risco)' }
export const RECUPERAVEL: Serie = { rotulo: 'Recuperável', cor: 'var(--recuperavel)' }
export const QUANTIDADE: Serie = { rotulo: 'Pedidos', cor: 'var(--quantidade)' }
export const FILAS: [Serie, Serie] = [
  { rotulo: 'Nossa fila', cor: 'var(--recuperavel)' },
  { rotulo: 'Ordem de chegada', cor: 'var(--neutra)' },
]

// Na curva, a cor diz a ordem da fila e o traço diz se há envio automático.
export const CURVA = [
  { campo: 'nossa_fila_com_envio', rotulo: 'Nossa fila, com envio automático', cor: FILAS[0].cor, tracejada: false },
  { campo: 'nossa_fila', rotulo: 'Nossa fila, sem envio automático', cor: FILAS[0].cor, tracejada: true },
  { campo: 'ordem_chegada', rotulo: 'Ordem de chegada, sem envio automático', cor: FILAS[1].cor, tracejada: true },
] as const
