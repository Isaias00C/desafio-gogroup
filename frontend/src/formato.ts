const inteiro = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 })
const decimal = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 })
const reaisInteiros = new Intl.NumberFormat('pt-BR', {
  style: 'currency',
  currency: 'BRL',
  maximumFractionDigits: 0,
})
const reaisComCentavos = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })
const reaisComSinal = new Intl.NumberFormat('pt-BR', {
  style: 'currency',
  currency: 'BRL',
  maximumFractionDigits: 0,
  signDisplay: 'exceptZero',
})
const reaisCurtos = new Intl.NumberFormat('pt-BR', {
  style: 'currency',
  currency: 'BRL',
  notation: 'compact',
  maximumFractionDigits: 1,
})

// O hífen permite quebrar a linha entre o sinal e o valor. O sinal de menos, não.
const comMenos = (texto: string) => texto.replace('-', '\u2212')

export const numero = (n: number) => inteiro.format(n)
export const numeroDecimal = (n: number) => decimal.format(n)
export const dinheiroInteiro = (n: number) => comMenos(reaisInteiros.format(n))
export const dinheiroCurto = (n: number) => comMenos(reaisCurtos.format(n))
/** Com centavos, para o valor de um caso só. */
export const dinheiro = (n: number) => comMenos(reaisComCentavos.format(n))
/** Recebe de 0 a 1: 0,28 vira "28%". */
export const porcentagem = (n: number) => `${decimal.format(n * 100)}%`
/** Recebe de 0 a 100. */
export const percentual = (n: number) => `${decimal.format(n)}%`

/** Diferença com o sinal sempre escrito: "+R$ 10", "−R$ 10". */
export const dinheiroComSinal = (n: number) => comMenos(reaisComSinal.format(n))

/** De AAAA-MM-DD para DD/MM/AAAA, sem passar por Date, que mudaria o dia conforme o fuso. */
export const data = (iso: string) => iso.slice(0, 10).split('-').reverse().join('/')

/** Data e hora de um instante, no fuso de quem está vendo. */
export const dataHora = (iso: string) =>
  new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })

/** Data e hora de um instante no horário de Brasília, seja qual for o fuso de quem vê. */
export const dataHoraDeBrasilia = (iso: string) =>
  new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Sao_Paulo' })

export const plural = (n: number, um: string, varios: string) => `${numero(n)} ${n === 1 ? um : varios}`
