import type { Consulta } from '../api.ts'
import { plural } from '../formato.ts'
import type { Liberados } from '../tipos.ts'
import { SemValor } from './FaixaNumeros.tsx'

/** Quantos reenvios e refações a IA já executou, do que veio na consulta. */
export default function FeitoPelaIa({ consulta }: { consulta: Consulta<Liberados> }) {
  if (!consulta.dados) return <SemValor consulta={consulta} />
  const feitos = consulta.dados.executados_pela_ia
  return feitos === undefined ? <small>Sem informação</small> : <>{plural(feitos, 'pedido', 'pedidos')}</>
}
