import { useSyncExternalStore } from 'react'

// A aprovação fica só neste navegador: o link é público e sem login (ver docs/api.md).

export type Situacao = 'aprovada' | 'recusada'
type Registro = { situacao: Situacao; decisao: string }
type Registros = Record<string, Registro>

const CHAVE = 'aprovacoes'

function ler(): Registros {
  try {
    const lido: unknown = JSON.parse(localStorage.getItem(CHAVE) ?? '{}')
    return lido !== null && typeof lido === 'object' && !Array.isArray(lido) ? (lido as Registros) : {}
  } catch {
    return {}
  }
}

let registros = ler()
const ouvintes = new Set<() => void>()

function avisarTodos() {
  for (const avisar of ouvintes) avisar()
}

// Outra aba do mesmo navegador aprovou ou recusou algo.
window.addEventListener('storage', (evento) => {
  if (evento.key !== CHAVE && evento.key !== null) return
  registros = ler()
  avisarTodos()
})

function assinar(avisar: () => void) {
  ouvintes.add(avisar)
  return () => void ouvintes.delete(avisar)
}

/** Guarda a situação de uma decisão. Nula desfaz. */
export function registrar(pedido: string, decisao: string, situacao: Situacao | null) {
  const { [pedido]: _, ...outros } = ler()
  registros = situacao ? { ...outros, [pedido]: { situacao, decisao } } : outros
  try {
    localStorage.setItem(CHAVE, JSON.stringify(registros))
  } catch {
    // Sem armazenamento (navegação privada, por exemplo), vale até recarregar a página.
  }
  avisarTodos()
}

/** Se a decisão do pedido mudou depois, a aprovação antiga deixa de valer. */
export function useAprovacao(pedido: string, decisao: string): Situacao | undefined {
  const registro = useSyncExternalStore(assinar, () => registros)[pedido]
  return registro?.decisao === decisao ? registro.situacao : undefined
}
