import { useEffect, useRef, type ReactNode } from 'react'
import { mudarUrl } from '../url.ts'

/** Painel lateral de um pedido. Fecha com Esc, pelo botão ou clicando fora. */
export default function Janela({ pedido, children }: { pedido: string; children: ReactNode }) {
  const janela = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    if (!janela.current?.open) janela.current?.showModal()
  }, [])

  return (
    <dialog
      ref={janela}
      className="detalhe"
      aria-labelledby="titulo-pedido"
      onClose={() => mudarUrl({ pedido: null })}
      onClick={(e) => e.target === e.currentTarget && e.currentTarget.close()}
    >
      <div className="detalhe-corpo">
        <div className="detalhe-topo">
          <h2 id="titulo-pedido">Pedido {pedido}</h2>
          <button type="button" className="botao" onClick={() => janela.current?.close()}>
            Fechar
          </button>
        </div>
        {children}
      </div>
    </dialog>
  )
}
