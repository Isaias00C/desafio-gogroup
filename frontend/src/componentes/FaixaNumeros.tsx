import type { ReactNode } from 'react'
import type { Consulta } from '../api.ts'

export type ItemFaixa = {
  id: string
  rotulo: ReactNode
  valor: ReactNode
  nota?: ReactNode
  /** Cor de texto própria do valor (classe em index.css). */
  classe?: string
}

/** Os números principais de uma tela, lado a lado num cartão só. */
export default function FaixaNumeros({ itens }: { itens: ItemFaixa[] }) {
  return (
    <dl className="faixa-numeros">
      {itens.map((item) => (
        <div key={item.id}>
          <dt>{item.rotulo}</dt>
          <dd className={item.classe}>{item.valor}</dd>
          {item.nota && <dd className="faixa-nota">{item.nota}</dd>}
        </div>
      ))}
    </dl>
  )
}

/** O lugar do número enquanto ele não existe. */
export function SemValor({ consulta }: { consulta: Consulta<unknown> }) {
  return consulta.erro ? <small>Indisponível</small> : <small role="status">Carregando…</small>
}
