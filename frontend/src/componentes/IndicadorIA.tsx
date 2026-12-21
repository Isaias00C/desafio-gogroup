import type { AnaliseResumida } from '../tipos.ts'

const SITUACOES = {
  passou: { rotulo: 'IA: passou nas travas', classe: 'etiqueta-ia' },
  precisa_de_voce: { rotulo: 'IA: precisa de você', classe: 'etiqueta-atencao' },
}

/**
 * O que a análise da IA concluiu sobre um caso. Nulo é "aguarda o agente"; ausente é uma API
 * que não informa, e aí não se afirma nada.
 */
export default function IndicadorIA({ analise }: { analise: Pick<AnaliseResumida, 'situacao'> | null | undefined }) {
  if (analise === undefined) return null
  const { rotulo, classe } = analise
    ? SITUACOES[analise.situacao]
    : { rotulo: 'Aguardando o agente', classe: 'etiqueta-neutra' }
  return (
    <span className="analise-ia">
      <span className={`etiqueta etiqueta-quebra ${classe}`}>{rotulo}</span>
    </span>
  )
}
