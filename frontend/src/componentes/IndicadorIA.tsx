import { numero, plural } from '../formato.ts'
import { nomeDaTrava } from '../travas.ts'
import type { AnaliseResumida, TravaCurta } from '../tipos.ts'
import Termo from './Termo.tsx'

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

/** As travas que barraram um caso, como marcas. */
export function MarcasDeTrava({ travas }: { travas: TravaCurta[] | undefined }) {
  return travas?.map((trava) => (
    <span key={trava.codigo} className="etiqueta etiqueta-quebra etiqueta-trava">
      Trava: {nomeDaTrava(trava)}
    </span>
  ))
}

/** A frase acima de cada lista. */
export function AnalisadosIA({ analisados, total }: { analisados: number | undefined; total: number }) {
  if (analisados === undefined) return null
  return (
    <p className="descricao">
      A IA analisou <strong>{numero(analisados)}</strong> de {plural(total, 'caso', 'casos')}.
      {analisados < total && ' Os demais aguardam o agente.'} Os envios são simulados: nada chega de verdade a ninguém.
      <Termo id="analiseIa" />
    </p>
  )
}
