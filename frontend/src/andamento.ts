import { useSyncExternalStore } from 'react'

// Quais pedidos o agente está analisando agora (GET /api/analises/andamento), numa só consulta para a tela toda.

const INTERVALO = 3000
/** Depois de um erro (ou num servidor sem a rota), a próxima tentativa espera mais. */
const INTERVALO_COM_ERRO = 15000

let analisando = new Set<string>()
/** A última lista que o servidor respondeu: um erro no meio não conta como análise terminada. */
let confirmados = new Set<string>()
/** Sobe quando alguma análise termina, para as listas buscarem o resultado. */
let revisao = 0
let relogio: number | undefined
let consultando = false
const ouvintes = new Set<() => void>()

async function consultar() {
  clearTimeout(relogio)
  if (consultando || document.hidden || ouvintes.size === 0) return
  consultando = true
  let pedidos: string[] | null = null
  try {
    const resposta = await fetch('/api/analises/andamento', { signal: AbortSignal.timeout(10000) })
    const corpo = resposta.ok ? await resposta.json() : null
    if (Array.isArray(corpo?.pedidos)) pedidos = corpo.pedidos
  } catch {
    // Sem resposta, a tela segue sem o indicador.
  }
  consultando = false

  const atuais = new Set(pedidos)
  let mudou = atuais.size !== analisando.size || [...atuais].some((p) => !analisando.has(p))
  analisando = atuais
  if (pedidos) {
    if ([...confirmados].some((p) => !atuais.has(p))) {
      revisao += 1
      mudou = true
    }
    confirmados = atuais
  }
  if (mudou) ouvintes.forEach((avisar) => avisar())
  clearTimeout(relogio)
  if (ouvintes.size > 0) relogio = window.setTimeout(consultar, pedidos ? INTERVALO : INTERVALO_COM_ERRO)
}

function assinar(avisar: () => void) {
  ouvintes.add(avisar)
  if (ouvintes.size === 1) {
    document.addEventListener('visibilitychange', consultar)
    relogio = window.setTimeout(consultar, 0)
  }
  return () => {
    ouvintes.delete(avisar)
    if (ouvintes.size === 0) {
      document.removeEventListener('visibilitychange', consultar)
      clearTimeout(relogio)
    }
  }
}

export const useAnalisando = (pedido: string) => useSyncExternalStore(assinar, () => analisando.has(pedido))

export const useRevisaoDasAnalises = () => useSyncExternalStore(assinar, () => revisao)
