import { useState, type CSSProperties, type ReactNode } from 'react'
import Dica, { type LinhaDica, type Posicao } from './Dica.tsx'
import Legenda from './Legenda.tsx'
import Link from './Link.tsx'
import type { Serie } from './series.ts'

type Linha = {
  id: string
  rotulo: string
  /** Um valor por série, na mesma ordem de `series`. */
  valores: number[]
  nota?: ReactNode
  /** Leva à lista de pedidos por trás da barra. */
  link?: string
  /** Cor própria da linha, para quando há uma série só. */
  cor?: string
  /** Linhas a mais na dica que aparece ao passar o ponteiro. */
  extra?: LinhaDica[]
}

type Props = {
  series: Serie[]
  linhas: Linha[]
  formatar: (n: number) => string
}

/** Barras horizontais a partir do zero, com o valor na ponta. Valores negativos vão para a esquerda. */
export default function Barras({ series, linhas, formatar }: Props) {
  const [ativa, setAtiva] = useState<{ linha: Linha; em: Posicao } | null>(null)
  const valores = linhas.flatMap((l) => l.valores)
  const menor = Math.min(0, ...valores)
  const extensao = Math.max(0, ...valores) - menor || 1

  return (
    <div
      className={menor < 0 ? 'barras barras-negativas' : 'barras'}
      style={{ '--zero': -menor / extensao } as CSSProperties}
    >
      {series.length > 1 && <Legenda series={series} />}
      <ul onPointerLeave={() => setAtiva(null)}>
        {linhas.map((linha) => (
          <li
            key={linha.id}
            onPointerMove={(e) => setAtiva({ linha, em: { x: e.clientX, y: e.clientY } })}
          >
            <div className="barras-rotulo">
              {linha.link ? <Link href={linha.link}>{linha.rotulo}</Link> : linha.rotulo}
              {linha.nota && <small>{linha.nota}</small>}
            </div>
            <div className="barras-area">
              {series.map((serie, i) => {
                const valor = linha.valores[i]
                return (
                  <div
                    key={serie.rotulo}
                    className={valor < 0 ? 'barra-linha barra-negativa' : 'barra-linha'}
                    style={{ '--parte': Math.abs(valor) / extensao } as CSSProperties}
                  >
                    {valor !== 0 && (
                      <span className="barra" style={{ background: linha.cor ?? serie.cor }} />
                    )}
                    <span className="barra-valor">
                      {series.length > 1 && <span className="so-leitor">{serie.rotulo}: </span>}
                      {formatar(valor)}
                    </span>
                  </div>
                )
              })}
            </div>
          </li>
        ))}
      </ul>
      {ativa && (
        <Dica
          em={ativa.em}
          titulo={ativa.linha.rotulo}
          linhas={[
            ...series.map((serie, i) => ({
              rotulo: serie.rotulo.toLowerCase(),
              valor: formatar(ativa.linha.valores[i]),
              cor: ativa.linha.cor ?? serie.cor,
            })),
            ...(ativa.linha.extra ?? []),
          ]}
        />
      )}
    </div>
  )
}
