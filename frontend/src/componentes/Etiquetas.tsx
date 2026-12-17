import { useAprovacao, type Situacao } from '../aprovacoes.ts'
import type { Excecao } from '../tipos.ts'

type Props = Pick<Excecao, 'order_id' | 'decisao' | 'origem' | 'requer_aprovacao'>

const TEXTOS: Record<Situacao, string> = { aprovada: '✓ Aprovada por você', recusada: '✕ Recusada por você' }

/** Quem decidiu e em que pé está a aprovação. Aparece na lista e no detalhe. */
export default function Etiquetas({ order_id, decisao, origem, requer_aprovacao }: Props) {
  const situacao = useAprovacao(order_id, decisao)
  return (
    <span className="etiquetas">
      <span className={origem === 'ia' ? 'etiqueta etiqueta-ia' : 'etiqueta'}>
        {origem === 'ia' ? 'Decidido por IA' : 'Decidido por regra'}
      </span>
      {requer_aprovacao && (
        <span className={`etiqueta etiqueta-${situacao ?? 'atencao'}`}>
          {situacao ? TEXTOS[situacao] : 'Precisa de aprovação'}
        </span>
      )}
    </span>
  )
}
