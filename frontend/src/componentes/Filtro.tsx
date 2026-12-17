import { useId, useRef, type ReactNode } from 'react'

export type FiltroAtivo = { id: string; rotulo: string; remover: () => void }

type Props = {
  ativos: FiltroAtivo[]
  /** Há algo para limpar, contando o que não vira etiqueta, como a busca. */
  podeLimpar: boolean
  limpar: () => void
  /** O que fica sempre à vista, ao lado do botão. */
  aVista?: ReactNode
  /** Os campos, mostrados na janela. */
  children: ReactNode
}

/** Um botão que abre os filtros numa janela por cima, com os ativos à vista. */
export default function Filtro({ ativos, podeLimpar, limpar, aVista, children }: Props) {
  const titulo = useId()
  const botao = useRef<HTMLButtonElement>(null)
  const janela = useRef<HTMLDialogElement>(null)
  const fechar = () => janela.current?.close()

  // Quando o controle clicado some, o foco volta para o botão do filtro.
  function eVoltar(acao: () => void) {
    acao()
    botao.current?.focus()
  }

  return (
    <div className="filtros">
      <div className="filtros-linha">
        {aVista}
        <button
          ref={botao}
          type="button"
          className="botao"
          aria-haspopup="dialog"
          onClick={() => janela.current?.showModal()}
        >
          Filtro{ativos.length > 0 && ` (${ativos.length})`}
        </button>
      </div>
      {podeLimpar && (
        <div className="filtros-ativos">
          {ativos.map((filtro) => (
            <button key={filtro.id} type="button" className="ficha-filtro" onClick={() => eVoltar(filtro.remover)}>
              <span className="so-leitor">Remover filtro </span>
              {filtro.rotulo}
              <span aria-hidden="true"> ✕</span>
            </button>
          ))}
          <button type="button" className="botao-texto" onClick={() => eVoltar(limpar)}>
            Limpar filtros
          </button>
        </div>
      )}
      <dialog
        ref={janela}
        className="janela-filtro"
        aria-labelledby={titulo}
        onClose={() => botao.current?.focus()}
        onClick={(e) => e.target === e.currentTarget && fechar()}
      >
        <div className="janela-filtro-corpo">
          <div className="janela-filtro-topo">
            <h2 id={titulo}>Filtro</h2>
            <button type="button" className="botao" onClick={fechar}>
              Fechar
            </button>
          </div>
          <div className="filtros-opcoes">{children}</div>
          <div className="acoes">
            <button type="button" className="botao botao-principal" onClick={fechar}>
              Ver resultados
            </button>
            {podeLimpar && (
              <button type="button" className="botao-texto" onClick={limpar}>
                Limpar filtros
              </button>
            )}
          </div>
        </div>
      </dialog>
    </div>
  )
}
