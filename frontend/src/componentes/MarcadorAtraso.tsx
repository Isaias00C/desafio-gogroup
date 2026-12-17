import { plural } from '../formato.ts'
import type { FaixaAtraso } from '../tipos.ts'
import { FAIXAS } from './faixas.ts'

/** Cor da faixa com os dias sempre escritos, para não depender só da cor. */
export default function MarcadorAtraso({ faixa, dias }: { faixa: FaixaAtraso; dias: number }) {
  return (
    <span className={`marcador faixa-${faixa}`}>
      {dias > 0 ? `${plural(dias, 'dia útil', 'dias úteis')} de atraso` : 'Sem atraso'}
    </span>
  )
}

export function LegendaAtraso() {
  return (
    <div className="legenda-atraso">
      <span>Atraso:</span>
      <ul>
        {FAIXAS.map((f) => (
          <li key={f.codigo} className={`marcador faixa-${f.codigo}`}>
            {f.rotulo}
          </li>
        ))}
      </ul>
    </div>
  )
}
