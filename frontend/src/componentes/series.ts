export type Serie = { rotulo: string; cor: string; tracejada?: boolean }

// Na curva, a cor diz a ordem da fila e o traço diz se há automação.
export const CURVA = [
  { campo: 'nossa_fila_com_envio', rotulo: 'Nossa fila, com automação (simulada)', cor: 'var(--recuperavel)', tracejada: false },
  { campo: 'nossa_fila', rotulo: 'Nossa fila, sem automação', cor: 'var(--recuperavel)', tracejada: true },
  { campo: 'ordem_chegada', rotulo: 'Ordem de chegada, sem automação', cor: 'var(--neutra)', tracejada: true },
] as const
