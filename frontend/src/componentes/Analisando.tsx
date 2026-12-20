import { useAnalisando } from '../andamento.ts'

/** Círculo girando ao lado do caso que o agente está analisando agora. */
export default function Analisando({ pedido }: { pedido: string }) {
  if (!useAnalisando(pedido)) return null
  return (
    <span className="analisando" role="status" title="Agente analisando">
      <span className="analisando-circulo" aria-hidden="true" />
      <span className="so-leitor">Agente analisando</span>
    </span>
  )
}
