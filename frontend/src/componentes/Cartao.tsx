import type { ReactNode } from 'react'

type Props = { titulo: string; descricao: string; inteiro?: boolean; children: ReactNode }

export default function Cartao({ titulo, descricao, inteiro, children }: Props) {
  return (
    <section className={inteiro ? 'cartao cartao-inteiro' : 'cartao'}>
      <h2>{titulo}</h2>
      <p className="descricao">{descricao}</p>
      {children}
    </section>
  )
}
