import { useRef, type KeyboardEvent } from 'react'
import { ABAS } from './abas/lista.ts'
import Protecao from './componentes/Protecao.tsx'
import ResumoGeral from './componentes/ResumoGeral.tsx'
import { mudarUrl, useParametros } from './url.ts'

export default function App() {
  const parametros = useParametros()
  const atual = ABAS.find((aba) => aba.id === parametros.get('aba')) ?? ABAS[0]
  const botoes = useRef<(HTMLButtonElement | null)[]>([])

  function abrir(indice: number) {
    const aba = ABAS[indice]
    if (aba !== atual) mudarUrl({ aba: indice === 0 ? null : aba.id, pedido: null })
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
          <Protecao>
            <ResumoGeral />
          </Protecao>
        </div>
      </header>
      <main className="largura">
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
        <div id="painel" role="tabpanel" aria-labelledby={`aba-${atual.id}`}>
          <Protecao key={atual.id}>
            <atual.Conteudo />
          </Protecao>
        </div>
      </main>
    </>
  )
}
