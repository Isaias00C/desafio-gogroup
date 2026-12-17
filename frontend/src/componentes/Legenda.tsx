import type { Serie } from './series.ts'

type Props = { series: Serie[]; forma?: 'barra' | 'linha' }

export default function Legenda({ series, forma = 'barra' }: Props) {
  return (
    <p className={`legenda legenda-${forma}`}>
      {series.map((serie) => (
        <span key={serie.rotulo}>
          <i
            style={
              forma === 'linha'
                ? { borderTopColor: serie.cor, borderTopStyle: serie.tracejada ? 'dashed' : 'solid' }
                : { background: serie.cor }
            }
          />
          {serie.rotulo}
        </span>
      ))}
    </p>
  )
}
