import type { FaixaAtraso } from '../tipos.ts'

/** Faixas de atraso, em dias úteis, na ordem da menor para a maior. */
export const FAIXAS: { codigo: FaixaAtraso; rotulo: string }[] = [
  { codigo: 'sem_atraso', rotulo: 'Sem atraso' },
  { codigo: 'de_1_a_2', rotulo: '1 a 2 dias úteis' },
  { codigo: 'de_3_a_5', rotulo: '3 a 5 dias úteis' },
  { codigo: 'de_6_a_10', rotulo: '6 a 10 dias úteis' },
  { codigo: 'mais_de_10', rotulo: 'Mais de 10 dias úteis' },
]

/** Para o detalhe do pedido, que traz os dias mas não a faixa. */
export function faixaDe(dias: number): FaixaAtraso {
  if (dias <= 0) return 'sem_atraso'
  if (dias <= 2) return 'de_1_a_2'
  if (dias <= 5) return 'de_3_a_5'
  return dias <= 10 ? 'de_6_a_10' : 'mais_de_10'
}
