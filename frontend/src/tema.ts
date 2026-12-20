import { useSyncExternalStore } from 'react'

// Tema claro ou escuro. Sem escolha, segue o sistema. A escolha guardada é aplicada
// antes da primeira pintura pelo script do index.html.

export type Tema = 'claro' | 'escuro'

const MUDOU = 'temamudou'
const escuroNoSistema = () => window.matchMedia('(prefers-color-scheme: dark)')

function assinar(avisar: () => void) {
  const sistema = escuroNoSistema()
  sistema.addEventListener('change', avisar)
  window.addEventListener(MUDOU, avisar)
  return () => {
    sistema.removeEventListener('change', avisar)
    window.removeEventListener(MUDOU, avisar)
  }
}

function temaAtual(): Tema {
  const escolhido = document.documentElement.dataset.tema
  if (escolhido === 'claro' || escolhido === 'escuro') return escolhido
  return escuroNoSistema().matches ? 'escuro' : 'claro'
}

export const useTema = () => useSyncExternalStore(assinar, temaAtual)

export function escolherTema(tema: Tema) {
  document.documentElement.dataset.tema = tema
  try {
    localStorage.setItem('tema', tema)
  } catch {
    // Sem armazenamento, a escolha vale só até recarregar.
  }
  window.dispatchEvent(new Event(MUDOU))
}
