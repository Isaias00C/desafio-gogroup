import { useMemo, useSyncExternalStore } from 'react'

// A aba, os filtros e o pedido aberto ficam na URL, para o link poder ser compartilhado.

const MUDOU = 'urlmudou'

/** Avisa quando a URL muda, pela página ou pelo botão voltar. Devolve como parar. */
export function aoMudarUrl(avisar: () => void) {
  window.addEventListener('popstate', avisar)
  window.addEventListener(MUDOU, avisar)
  return () => {
    window.removeEventListener('popstate', avisar)
    window.removeEventListener(MUDOU, avisar)
  }
}

export function useParametros(): URLSearchParams {
  const busca = useSyncExternalStore(aoMudarUrl, () => window.location.search)
  return useMemo(() => new URLSearchParams(busca), [busca])
}

/** Número de página guardado na URL. Ausente ou inválido é a primeira. */
export const paginaDe = (parametros: URLSearchParams, nome: string) =>
  Math.max(1, Number.parseInt(parametros.get(nome) ?? '', 10) || 1)

/** Vai para outro endereço da própria página, como um link. */
export function abrirUrl(endereco: string) {
  window.history.pushState(null, '', endereco)
  window.dispatchEvent(new Event(MUDOU))
}

/** Aplica as mudanças na URL. Valor vazio ou nulo remove o parâmetro. */
export function mudarUrl(mudancas: Record<string, string | null>, modo: 'nova' | 'substituir' = 'nova') {
  const parametros = new URLSearchParams(window.location.search)
  for (const [nome, valor] of Object.entries(mudancas)) {
    if (valor) parametros.set(nome, valor)
    else parametros.delete(nome)
  }
  const texto = parametros.toString()
  const endereco = window.location.pathname + (texto ? `?${texto}` : '')
  if (modo === 'nova') return abrirUrl(endereco)
  window.history.replaceState(null, '', endereco)
  window.dispatchEvent(new Event(MUDOU))
}
