import { useApi } from './api.ts'
import type { Liberados } from './tipos.ts'

/** O dia 1 do teto é hoje. Só os totais interessam. */
export const useLiberadosHoje = () => useApi<Liberados>('/api/liberados?dia=1&por_pagina=1')
