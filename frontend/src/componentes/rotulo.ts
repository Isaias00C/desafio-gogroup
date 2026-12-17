import { useApi } from '../api.ts'
import { legivel } from '../formato.ts'
import type { Filtros, GrupoFiltro } from '../tipos.ts'

export type Rotulo = (grupo: GrupoFiltro, codigo: string) => string

/** Os textos dos códigos vêm das opções dos filtros. */
export function useRotulo() {
  const filtros = useApi<Filtros>('/api/excecoes/filtros')
  const rotulo: Rotulo = (grupo, codigo) =>
    filtros.dados?.[grupo].find((o) => o.codigo === codigo)?.rotulo ?? legivel(codigo)
  return { filtros, rotulo }
}
