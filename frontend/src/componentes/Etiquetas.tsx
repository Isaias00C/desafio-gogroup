import { useAprovacao, type Situacao } from '../aprovacoes.ts'
import type { Excecao } from '../tipos.ts'

type Props = Pick<
  Excecao,
  'order_id' | 'decisao' | 'origem' | 'requer_aprovacao' | 'envio_automatico' | 'para_pessoa_motivo'
>

const TEXTOS: Record<Situacao, string> = { aprovada: '✓ Aprovada por você', recusada: '✕ Recusada por você' }

/** Se a mensagem saiu sozinha (sempre simulada) ou ficou para uma pessoa. */
export function EtiquetaEnvio({ enviado }: { enviado: boolean }) {
  return enviado ? (
    <span className="etiqueta etiqueta-enviada">
      <span aria-hidden="true">✉ </span>Mensagem enviada (simulada)
    </span>
  ) : (
    <span className="etiqueta etiqueta-pessoa">Precisa de pessoa</span>
  )
}

/** Quem decidiu, o envio e em que pé está a aprovação. Aparece na lista e no detalhe. */
export default function Etiquetas(props: Props) {
  const { order_id, decisao, origem, requer_aprovacao, envio_automatico, para_pessoa_motivo } = props
  const situacao = useAprovacao(order_id, decisao)
  return (
    <span className="etiquetas">
      <span className={origem === 'ia' ? 'etiqueta etiqueta-ia' : 'etiqueta'}>
        {origem === 'ia' ? 'Decidido por IA' : 'Decidido por regra'}
      </span>
      {(envio_automatico || para_pessoa_motivo) && <EtiquetaEnvio enviado={envio_automatico} />}
      {requer_aprovacao && (
        <span className={`etiqueta etiqueta-${situacao ?? 'atencao'}`}>
          {situacao ? TEXTOS[situacao] : 'Precisa de aprovação'}
        </span>
      )}
    </span>
  )
}
