import type { ReactNode } from 'react'

type Props = { titulo: ReactNode; descricao?: ReactNode; children: ReactNode }

export default function Cartao({ titulo, descricao, children }: Props) {
  return (
    <section className="cartao">
      <h3>{titulo}</h3>
      {descricao && <p className="descricao">{descricao}</p>}
      {children}
    </section>
  )
}
