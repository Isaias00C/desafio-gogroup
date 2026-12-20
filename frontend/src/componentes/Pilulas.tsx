import { numero } from '../formato.ts'

type Opcao<I> = { id: I; rotulo: string; total: number }

type Props<I> = { nome: string; opcoes: Opcao<I>[]; ativa: I; escolher: (id: I) => void }

/** Filtro de escolha única em botões arredondados, cada um com a sua quantidade. */
export default function Pilulas<I extends string | null>({ nome, opcoes, ativa, escolher }: Props<I>) {
  return (
    <div className="pilulas" role="group" aria-label={nome}>
      {opcoes.map((o) => (
        <button key={o.rotulo} type="button" aria-pressed={o.id === ativa} onClick={() => escolher(o.id)}>
          {o.rotulo} ({numero(o.total)})
        </button>
      ))}
    </div>
  )
}
