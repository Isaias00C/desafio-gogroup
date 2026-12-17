import { useLayoutEffect, useRef, useState } from 'react'

export type Posicao = { x: number; y: number }
export type LinhaDica = { rotulo: string; valor: string; cor?: string }

type Props = { em: Posicao; titulo: string; linhas: LinhaDica[] }

/** Caixa que acompanha o ponteiro nos gráficos. Os valores principais também estão escritos na página. */
export default function Dica({ em, titulo, linhas }: Props) {
  const caixa = useRef<HTMLDivElement>(null)
  const [tamanho, setTamanho] = useState({ largura: 0, altura: 0 })

  useLayoutEffect(() => {
    const el = caixa.current
    if (el) setTamanho({ largura: el.offsetWidth, altura: el.offsetHeight })
  }, [titulo])

  const folga = 14
  const margem = 8
  const cabe = em.x + folga + tamanho.largura + margem <= document.documentElement.clientWidth
  const left = cabe ? em.x + folga : Math.max(margem, em.x - folga - tamanho.largura)
  const top = Math.max(margem, em.y - folga - tamanho.altura)

  return (
    <div className="dica" ref={caixa} style={{ left, top }} aria-hidden="true">
      <p>{titulo}</p>
      {linhas.map((linha) => (
        <p key={linha.rotulo} className="dica-linha">
          {linha.cor && <i style={{ background: linha.cor }} />}
          <strong>{linha.valor}</strong> {linha.rotulo}
        </p>
      ))}
    </div>
  )
}
