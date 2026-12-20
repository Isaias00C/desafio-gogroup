import { CORRIDA } from './series.ts'

export type Medida = {
  id: string
  titulo: string
  chegada: number
  agente: number
  formatar: (n: number) => string
}

const LADOS = [
  { campo: 'chegada', rotulo: 'Ordem de chegada' },
  { campo: 'agente', rotulo: 'Agente e time' },
] as const

/** Um gráfico por medida, cada um na sua escala, com as cores da curva da corrida. */
export default function BarrasComparadas({ medidas }: { medidas: Medida[] }) {
  return (
    <div className="comparadas">
      {medidas.map((m) => (
        <figure key={m.id} className="cartao">
          <figcaption>{m.titulo}</figcaption>
          <dl>
            {LADOS.map(({ campo, rotulo }) => (
              <div key={campo}>
                <dt>{rotulo}</dt>
                <dd>
                  <span className="comparada-trilho" aria-hidden="true">
                    <span
                      style={{
                        width: `${(m[campo] / (Math.max(m.chegada, m.agente) || 1)) * 100}%`,
                        background: CORRIDA.find((s) => s.campo === campo)!.cor,
                      }}
                    />
                  </span>
                  <strong>{m.formatar(m[campo])}</strong>
                </dd>
              </div>
            ))}
          </dl>
        </figure>
      ))}
    </div>
  )
}
