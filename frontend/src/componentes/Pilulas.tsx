import { numero } from '../formato.ts'

/** `total` em texto já vem formatado, como um valor em reais. */
type Opcao<I> = { id: I; rotulo: string; total: number | string }

type Props<I> = { nome: string; opcoes: Opcao<I>[]; ativa: I; escolher: (id: I) => void }

/** Filtro de escolha única em botões arredondados, cada um com a sua quantidade. */
export default function Pilulas<I extends string | null>({ nome, opcoes, ativa, escolher }: Props<I>) {
  return (
    <div className="pilulas" role="group" aria-label={nome}>
      {opcoes.map((o) => (
        <button key={o.rotulo} type="button" aria-pressed={o.id === ativa} onClick={() => escolher(o.id)}>
          {o.rotulo} ({typeof o.total === 'number' ? numero(o.total) : o.total})
        </button>
      ))}
    </div>
  )
}
