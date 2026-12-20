import { dataHora } from '../formato.ts'
import type { Briefing } from '../tipos.ts'

/** De onde vêm os números e quem escreveu a frase de destaque. */
export default function OrigemBriefing({ briefing }: { briefing: Briefing }) {
  return (
    <p className="origem">
      {briefing.origem_dados}. Gerado em {dataHora(briefing.gerado_em)}.{' '}
      {briefing.autor === 'ia' ? 'Destaque escrito pela IA e conferido pelo código.' : 'Destaque montado por regra.'}
    </p>
  )
}
