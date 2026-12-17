import { useEffect, useRef, type KeyboardEvent } from 'react'
import { ABAS } from './abas/lista.ts'
import { useApi } from './api.ts'
import { GRUPOS_FILTRO } from './componentes/filtros.ts'
import Protecao from './componentes/Protecao.tsx'
import { data } from './formato.ts'
import type { Resumo } from './tipos.ts'
import { mudarUrl, useParametros } from './url.ts'

// Links antigos da lista não traziam `aba`: continuam abrindo as exceções.
const DA_LISTA = ['ver', 'pedido', 'busca', 'ordenar', 'direcao', 'pagina', 'por_pagina']

export default function App() {
  const parametros = useParametros()
  const pedida = parametros.get('aba')
  const linkDaLista =
    !pedida && [...DA_LISTA, ...GRUPOS_FILTRO.map((g) => g.id)].some((nome) => parametros.has(nome))
  const atual = ABAS.find((aba) => aba.id === (linkDaLista ? 'excecoes' : pedida)) ?? ABAS[0]
  const botoes = useRef<(HTMLButtonElement | null)[]>([])
  const resumo = useApi<Resumo>('/api/resumo')

  useEffect(() => {
    if (linkDaLista) mudarUrl({ aba: 'excecoes' }, 'substituir')
  }, [linkDaLista])

  function abrir(indice: number) {
    const aba = ABAS[indice]
    if (aba !== atual) mudarUrl({ aba: aba.id, pedido: null })
  }

  function teclado(evento: KeyboardEvent) {
    const i = ABAS.indexOf(atual)
    const destinos: Record<string, number> = {
      ArrowRight: (i + 1) % ABAS.length,
      ArrowLeft: (i - 1 + ABAS.length) % ABAS.length,
      Home: 0,
      End: ABAS.length - 1,
    }
    const destino = destinos[evento.key]
    if (destino === undefined) return
    evento.preventDefault()
    abrir(destino)
    botoes.current[destino]?.focus()
  }

  return (
    <>
      <header className="topo">
        <div className="largura">
          <div className="topo-titulo">
            <h1>Exceções de pedidos</h1>
            {resumo.dados && <p>Situação em {data(resumo.dados.data_referencia)}</p>}
          </div>
          <nav>
            <div className="abas" role="tablist" aria-label="Seções" onKeyDown={teclado}>
              {ABAS.map((aba, i) => (
                <button
                  key={aba.id}
                  ref={(el) => {
                    botoes.current[i] = el
                  }}
                  type="button"
                  role="tab"
                  id={`aba-${aba.id}`}
                  aria-selected={aba === atual}
                  aria-controls="painel"
                  tabIndex={aba === atual ? 0 : -1}
                  onClick={() => abrir(i)}
                >
                  {aba.rotulo}
                </button>
              ))}
            </div>
          </nav>
        </div>
      </header>
      <main className="largura">
        <div id="painel" role="tabpanel" aria-labelledby={`aba-${atual.id}`}>
          <Protecao key={atual.id}>
            <atual.Conteudo />
          </Protecao>
        </div>
      </main>
    </>
  )
}
