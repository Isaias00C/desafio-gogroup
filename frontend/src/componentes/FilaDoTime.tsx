import { useState } from 'react'
import { data, numero } from '../formato.ts'
import type { Acompanhamento } from '../tipos.ts'
import Dica, { type Posicao } from './Dica.tsx'
import Legenda from './Legenda.tsx'

type Dia = Acompanhamento['dias'][number]

const PARTES = [
  { campo: 'tratados_pelo_time', rotulo: 'Tratados no dia', cor: 'var(--quantidade)' },
  { campo: 'restam_na_fila', rotulo: 'Ficam para o dia seguinte', cor: 'var(--neutra)' },
] as const

const nomeDe = (dia: Dia) => (dia.dia === 0 ? 'Hoje' : `Dia ${numero(dia.dia)}`)
const comData = (dia: Dia) => `${nomeDe(dia)}, ${data(dia.data).slice(0, 5)}`

/** Uma barra por dia, do tamanho da fila do time, com o que cada dia trata e o que sobra. */
export default function FilaDoTime({ dias }: { dias: Dia[] }) {
  const [ativo, setAtivo] = useState<{ dia: Dia; em: Posicao } | null>(null)
  const maior = Math.max(1, ...dias.map((d) => d.fila_do_time))

  return (
    <>
      <Legenda series={[...PARTES]} />
      <ul className="dias" onPointerLeave={() => setAtivo(null)}>
        {dias.map((dia) => (
          <li key={dia.dia} onPointerMove={(e) => setAtivo({ dia, em: { x: e.clientX, y: e.clientY } })}>
            <span>{nomeDe(dia)}</span>
            <div aria-hidden="true">
              <div className="partes" style={{ width: `${(dia.fila_do_time / maior) * 100}%` }}>
                {PARTES.filter((p) => dia[p.campo] > 0).map((p) => (
                  <span key={p.campo} style={{ background: p.cor, flexGrow: dia[p.campo] }} />
                ))}
              </div>
            </div>
            <small>
              {numero(dia.fila_do_time)} na fila · {numero(dia.voltaram_para_fila)}{' '}
              {dia.voltaram_para_fila === 1 ? 'voltou' : 'voltaram'}
            </small>
          </li>
        ))}
      </ul>
      {ativo && (
        <Dica
          em={ativo.em}
          titulo={comData(ativo.dia)}
          linhas={PARTES.map((p) => ({
            rotulo: p.rotulo.toLowerCase(),
            valor: numero(ativo.dia[p.campo]),
            cor: p.cor,
          }))}
        />
      )}
      <details className="tabela-grafico">
        <summary>Ver a fila do time em tabela</summary>
        <div className="rolagem" tabIndex={0} role="group" aria-label="Fila do time por dia simulado">
          <table>
            <thead>
              <tr>
                <th scope="col">Dia</th>
                <th scope="col">Voltaram</th>
                <th scope="col">Na fila</th>
                <th scope="col">Tratados</th>
                <th scope="col">Sobram</th>
              </tr>
            </thead>
            <tbody>
              {dias.map((dia) => (
                <tr key={dia.dia}>
                  <th scope="row">{comData(dia)}</th>
                  <td>{numero(dia.voltaram_para_fila)}</td>
                  <td>{numero(dia.fila_do_time)}</td>
                  <td>{numero(dia.tratados_pelo_time)}</td>
                  <td>{numero(dia.restam_na_fila)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  )
}
