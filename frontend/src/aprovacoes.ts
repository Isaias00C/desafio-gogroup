import { useSyncExternalStore } from 'react'

// A resposta (aprovar ou recusar) fica só neste navegador: o link é público e sem login (ver docs/api.md).

export type Situacao = 'aprovada' | 'recusada'
/** `rotulo` e `quando` faltam nas respostas guardadas por versões anteriores. */
type Registro = { situacao: Situacao; decisao: string; rotulo?: string; quando?: string }

export const RESPOSTAS: Record<Situacao, string> = {
  aprovada: '✓ Você aprovou',
  recusada: '✕ Você recusou',
}
type Registros = Record<string, Registro>

const CHAVE = 'aprovacoes'

function ler(): Registros {
  try {
    const lido: unknown = JSON.parse(localStorage.getItem(CHAVE) ?? '{}')
    if (lido === null || typeof lido !== 'object' || Array.isArray(lido)) return {}
    // Só entram aprovações e recusas: registros de outro tipo, de versões anteriores, são ignorados.
    return Object.fromEntries(
      Object.entries(lido as Registros).filter(([, r]) => r?.situacao === 'aprovada' || r?.situacao === 'recusada'),
    )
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
export function registrar(pedido: string, decisao: string, situacao: Situacao | null, rotulo?: string) {
  const { [pedido]: _, ...outros } = ler()
  const quando = new Date().toISOString()
  registros = situacao ? { ...outros, [pedido]: { situacao, decisao, rotulo, quando } } : outros
  try {
    localStorage.setItem(CHAVE, JSON.stringify(registros))
  } catch {
    // Sem armazenamento (navegação privada, por exemplo), vale até recarregar a página.
  }
  avisarTodos()
}

/** Se o caso já foi aprovado para esta decisão: aí ele sai da lista em aberto. */
export const foiAprovado = (registros: Registros, chave: string, decisao: string) =>
  registros[chave]?.situacao === 'aprovada' && registros[chave].decisao === decisao

/** As respostas guardadas, por pedido. Só valem enquanto a decisão do pedido for a mesma. */
export const useAprovacoes = () => useSyncExternalStore(assinar, () => registros)
