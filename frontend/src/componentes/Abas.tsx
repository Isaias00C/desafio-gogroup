import { useRef, type KeyboardEvent } from 'react'

type Props = {
  nome: string
  opcoes: { id: string; rotulo: string }[]
  ativa: string
  escolher: (id: string) => void
  /** Começo do `id` de cada aba, para o painel apontar para a ativa. */
  prefixo: string
  /** `id` do painel que as abas trocam. */
  painel: string
  classe?: string
}

/** Lista de abas, com as setas, Home e End no teclado. */
export default function Abas({ nome, opcoes, ativa, escolher, prefixo, painel, classe }: Props) {
  const botoes = useRef<(HTMLButtonElement | null)[]>([])

  function teclado(evento: KeyboardEvent) {
    const i = opcoes.findIndex((o) => o.id === ativa)
    const destinos: Record<string, number> = {
      ArrowRight: (i + 1) % opcoes.length,
      ArrowLeft: (i - 1 + opcoes.length) % opcoes.length,
      Home: 0,
      End: opcoes.length - 1,
    }
    const destino = destinos[evento.key]
    if (destino === undefined) return
    evento.preventDefault()
    escolher(opcoes[destino].id)
    botoes.current[destino]?.focus()
  }

  return (
    <div className={classe ? `abas ${classe}` : 'abas'} role="tablist" aria-label={nome} onKeyDown={teclado}>
      {opcoes.map((o, i) => (
        <button
          key={o.id}
          ref={(el) => {
            botoes.current[i] = el
          }}
          type="button"
          role="tab"
          id={`${prefixo}-${o.id}`}
          aria-selected={o.id === ativa}
          aria-controls={painel}
          tabIndex={o.id === ativa ? 0 : -1}
          onClick={() => escolher(o.id)}
        >
          {o.rotulo}
        </button>
      ))}
    </div>
  )
}
