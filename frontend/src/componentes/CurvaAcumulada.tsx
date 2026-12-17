import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { dinheiroCurto, dinheiroInteiro, numero } from '../formato.ts'
import type { PontoCurva } from '../tipos.ts'
import Dica, { type Posicao } from './Dica.tsx'
import Legenda from './Legenda.tsx'
import { FILAS } from './series.ts'

const ALTURA = 300
const MARGEM = { topo: 12, direita: 14, base: 44, esquerda: 70 }
const [NOSSA, CHEGADA] = FILAS

/** Marcas redondas do eixo, cobrindo de `min` a `max`. */
function marcas(min: number, max: number): number[] {
  const bruto = (max - min) / 5 || 1
  const base = 10 ** Math.floor(Math.log10(bruto))
  const passo = [1, 2, 2.5, 5, 10].map((m) => m * base).find((p) => p >= bruto) ?? bruto
  const primeira = Math.floor(min / passo)
  const ultima = Math.ceil(max / passo)
  return Array.from({ length: ultima - primeira + 1 }, (_, i) => (primeira + i) * passo)
}

export default function CurvaAcumulada({ pontos }: { pontos: PontoCurva[] }) {
  const area = useRef<HTMLDivElement>(null)
  const [largura, setLargura] = useState(0)
  const [ativo, setAtivo] = useState<{ i: number; em: Posicao } | null>(null)

  useEffect(() => {
    const el = area.current
    if (!el) return
    const observador = new ResizeObserver(([entrada]) => setLargura(entrada.contentRect.width))
    observador.observe(el)
    return () => observador.disconnect()
  }, [])

  const ultimo = pontos.length - 1
  const valores = pontos.flatMap((p) => [p.nossa_fila, p.ordem_chegada])
  const eixo = marcas(Math.min(0, ...valores), Math.max(0, ...valores))
  const min = eixo[0]
  const max = eixo[eixo.length - 1]
  const fim = largura - MARGEM.direita
  const x = (i: number) => MARGEM.esquerda + (i / Math.max(1, ultimo)) * (fim - MARGEM.esquerda)
  const y = (v: number) =>
    MARGEM.topo + (1 - (v - min) / (max - min || 1)) * (ALTURA - MARGEM.topo - MARGEM.base)
  const tracado = (campo: 'nossa_fila' | 'ordem_chegada') =>
    pontos.map((p, i) => `${i ? 'L' : 'M'}${x(i)},${y(p[campo])}`).join('')

  function apontar(evento: PointerEvent<HTMLDivElement>) {
    const { left } = evento.currentTarget.getBoundingClientRect()
    const proporcao = (evento.clientX - left - MARGEM.esquerda) / (fim - MARGEM.esquerda)
    const i = Math.min(ultimo, Math.max(0, Math.round(proporcao * ultimo)))
    setAtivo({ i, em: { x: evento.clientX, y: evento.clientY } })
  }

  function irPara(i: number) {
    const caixa = area.current?.getBoundingClientRect()
    if (caixa) setAtivo({ i, em: { x: caixa.left + x(i), y: caixa.top + y(pontos[i].nossa_fila) } })
  }

  function teclado(evento: KeyboardEvent) {
    const atual = ativo?.i ?? 0
    const destinos: Record<string, number> = {
      ArrowRight: Math.min(ultimo, atual + 1),
      ArrowLeft: Math.max(0, atual - 1),
      Home: 0,
      End: ultimo,
    }
    const destino = destinos[evento.key]
    if (destino === undefined) return
    evento.preventDefault()
    irPara(destino)
  }

  const ponto = ativo && pontos[ativo.i]

  return (
    <div>
      <Legenda series={FILAS} forma="linha" />
      <div
        ref={area}
        className="curva"
        style={{ height: ALTURA }}
        tabIndex={0}
        role="img"
        aria-label="Valor recuperável acumulado por dia de trabalho, na nossa fila e na ordem de chegada. Os valores estão na tabela abaixo do gráfico."
        onPointerMove={apontar}
        onPointerDown={apontar}
        onPointerLeave={() => setAtivo(null)}
        onFocus={(e) => e.currentTarget.matches(':focus-visible') && irPara(0)}
        onBlur={() => setAtivo(null)}
        onKeyDown={teclado}
      >
        {largura > 0 && (
          <svg width={largura} height={ALTURA} aria-hidden="true">
            {eixo.map((v) => (
              <g key={v}>
                <line
                  className={v === 0 ? 'eixo' : 'grade'}
                  x1={MARGEM.esquerda}
                  x2={fim}
                  y1={y(v)}
                  y2={y(v)}
                />
                <text x={MARGEM.esquerda - 8} y={y(v)} dy="0.32em" textAnchor="end">
                  {dinheiroCurto(v)}
                </text>
              </g>
            ))}
            {pontos.map(
              (p, i) =>
                (largura >= 480 || i % 2 === 0) && (
                  <text key={p.dia} x={x(i)} y={ALTURA - MARGEM.base + 18} textAnchor="middle">
                    {p.dia}
                  </text>
                ),
            )}
            <text x={(MARGEM.esquerda + fim) / 2} y={ALTURA - 6} textAnchor="middle">
              Dias de trabalho
            </text>
            {ativo && (
              <line
                className="mira"
                x1={x(ativo.i)}
                x2={x(ativo.i)}
                y1={MARGEM.topo}
                y2={ALTURA - MARGEM.base}
              />
            )}
            <path d={tracado('ordem_chegada')} style={{ stroke: CHEGADA.cor }} />
            <path d={tracado('nossa_fila')} style={{ stroke: NOSSA.cor }} />
            {ativo && ponto && (
              <>
                <circle cx={x(ativo.i)} cy={y(ponto.ordem_chegada)} r="5" style={{ fill: CHEGADA.cor }} />
                <circle cx={x(ativo.i)} cy={y(ponto.nossa_fila)} r="5" style={{ fill: NOSSA.cor }} />
              </>
            )}
          </svg>
        )}
      </div>
      {ativo && ponto && (
        <Dica
          em={ativo.em}
          titulo={`Dia ${ponto.dia}, ${numero(ponto.pedidos)} pedidos tratados`}
          linhas={[
            { rotulo: 'na nossa fila', valor: dinheiroInteiro(ponto.nossa_fila), cor: NOSSA.cor },
            { rotulo: 'na ordem de chegada', valor: dinheiroInteiro(ponto.ordem_chegada), cor: CHEGADA.cor },
            { rotulo: 'de diferença', valor: dinheiroInteiro(ponto.nossa_fila - ponto.ordem_chegada) },
          ]}
        />
      )}
      <details className="tabela-grafico">
        <summary>Ver os valores em tabela</summary>
        <table>
          <thead>
            <tr>
              <th scope="col">Dia</th>
              <th scope="col">Pedidos</th>
              <th scope="col">{NOSSA.rotulo}</th>
              <th scope="col">{CHEGADA.rotulo}</th>
            </tr>
          </thead>
          <tbody>
            {pontos.map((p) => (
              <tr key={p.dia}>
                <th scope="row">{p.dia}</th>
                <td>{numero(p.pedidos)}</td>
                <td>{dinheiroInteiro(p.nossa_fila)}</td>
                <td>{dinheiroInteiro(p.ordem_chegada)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  )
}
