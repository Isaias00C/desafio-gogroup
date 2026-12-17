const inteiro = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 })
const decimal = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 })
const reais = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })
const reaisInteiros = new Intl.NumberFormat('pt-BR', {
  style: 'currency',
  currency: 'BRL',
  maximumFractionDigits: 0,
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
export const dinheiro = (n: number) => comMenos(reais.format(n))
export const dinheiroInteiro = (n: number) => comMenos(reaisInteiros.format(n))
export const dinheiroCurto = (n: number) => comMenos(reaisCurtos.format(n))
/** Recebe de 0 a 100. */
export const percentual = (n: number) => `${decimal.format(n)}%`

/** Diferença em palavras, para não depender do sinal: "R$ 10 a mais", "R$ 10 a menos". */
export function diferenca(n: number) {
  if (Math.round(n) === 0) return 'O mesmo valor'
  return `${dinheiroInteiro(Math.abs(n))} a ${n > 0 ? 'mais' : 'menos'}`
}

/** De AAAA-MM-DD para DD/MM/AAAA, sem passar por Date, que mudaria o dia conforme o fuso. */
export const data = (iso: string) => iso.slice(0, 10).split('-').reverse().join('/')

/** Data e hora de um instante, no fuso de quem está vendo. */
export const dataHora = (iso: string) =>
  new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })

/** Reserva para quando a API não manda o rótulo de um código. */
export function legivel(codigo: string) {
  const texto = codigo.replaceAll('_', ' ')
  return texto.charAt(0).toUpperCase() + texto.slice(1)
}

export const plural = (n: number, um: string, varios: string) => `${numero(n)} ${n === 1 ? um : varios}`
