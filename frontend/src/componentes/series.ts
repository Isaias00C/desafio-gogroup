export type Serie = { rotulo: string; cor: string; tracejada?: boolean }

// A corrida: a fila antiga em cinza e tracejada.
export const CORRIDA = [
  { campo: 'agente', rotulo: 'Agente de IA mais o time (projeção)', cor: 'var(--recuperavel)', tracejada: false },
  { campo: 'chegada', rotulo: 'Fila antiga: ordem de chegada, só o time', cor: 'var(--neutra)', tracejada: true },
] as const
