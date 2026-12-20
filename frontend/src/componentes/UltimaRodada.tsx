import { dataHoraDeBrasilia, plural } from '../formato.ts'
import type { Analises } from '../tipos.ts'

/** Quando a IA rodou pela última vez. Sem a informação, nada aparece. */
export default function UltimaRodada({ rodada }: { rodada: Analises['ultima_rodada'] }) {
  if (!rodada) return null
  return (
    <p className="descricao">
      Última rodada da IA: <strong>{dataHoraDeBrasilia(rodada.quando)}</strong> (horário de Brasília),{' '}
      {plural(rodada.analisados_na_rodada, 'caso analisado', 'casos analisados')}.
    </p>
  )
}
