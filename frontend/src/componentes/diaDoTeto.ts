import { data, numero } from '../formato.ts'

/** "Hoje, 30/09" para o dia 1 do teto; "2º dia, 01/10" para os seguintes. */
export const nomeDoDiaDoTeto = (dia: number, iso: string) =>
  `${dia === 1 ? 'Hoje' : `${numero(dia)}º dia`}, ${data(iso).slice(0, 5)}`
