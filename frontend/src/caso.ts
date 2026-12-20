import { mudarUrl } from './url.ts'

// O caso aberto fica na URL (`?caso=GC0000001`): o link abre direto e o botão voltar fecha.

/** Verdadeiro se este caso foi aberto por um clique, o que deixou uma entrada no histórico. */
let abertoPorClique = false

export function abrirCaso(pedido: string) {
  abertoPorClique = true
  mudarUrl({ caso: pedido })
}

/** Fecha desfazendo a entrada do clique. Num link aberto direto, só tira o caso da URL. */
export function fecharCaso() {
  if (abertoPorClique) {
    abertoPorClique = false
    window.history.back()
  } else {
    mudarUrl({ caso: null }, 'substituir')
  }
}
