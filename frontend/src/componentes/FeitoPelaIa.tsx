import type { Consulta } from '../api.ts'
import { plural } from '../formato.ts'
import type { Liberados } from '../tipos.ts'
import { SemValor } from './FaixaNumeros.tsx'

/** Quantos reenvios, refações e reembolsos a IA decidiu e nenhuma trava barrou. O envio é simulado. */
export default function FeitoPelaIa({ consulta }: { consulta: Consulta<Liberados> }) {
  if (!consulta.dados) return <SemValor consulta={consulta} />
  return <>{plural(consulta.dados.total, 'pedido', 'pedidos')}</>
}
