import { useState } from 'react'
import { data, dinheiroInteiro, numero } from '../formato.ts'
import type { Acompanhamento } from '../tipos.ts'
import Dica, { type Posicao } from './Dica.tsx'
import { ESTADOS } from './estados.ts'
import Legenda from './Legenda.tsx'

type Dia = Acompanhamento['dias'][number]

const nomeDe = (dia: Dia) => (dia.dia === 0 ? 'Hoje' : `Dia ${numero(dia.dia)}`)
const comData = (dia: Dia) => `${nomeDe(dia)}, ${data(dia.data).slice(0, 5)}`

/**
 * Uma barra a cada dois dias, dividida pela situação dos casos. Todos os dias estão na tabela
 * logo abaixo.
 */
export default function DiasEmpilhados({ dias }: { dias: Dia[] }) {
  const [ativo, setAtivo] = useState<{ dia: Dia; em: Posicao } | null>(null)
  const mostrados = dias.filter((_, i) => i % 2 === 0 || i === dias.length - 1)
  return (
    <>
      <Legenda series={ESTADOS} />
      <ul className="dias" onPointerLeave={() => setAtivo(null)}>
        {mostrados.map((dia) => (
          <li key={dia.dia} onPointerMove={(e) => setAtivo({ dia, em: { x: e.clientX, y: e.clientY } })}>
            <span>{nomeDe(dia)}</span>
            <div className="partes" aria-hidden="true">
              {ESTADOS.filter((e) => dia[e.campo] > 0).map((e) => (
                <span key={e.campo} style={{ background: e.cor, flexGrow: dia[e.campo] }} />
              ))}
            </div>
            <small>
              {numero(dia.encerrado)} {dia.encerrado === 1 ? 'encerrado' : 'encerrados'} ·{' '}
              {numero(dia.aguardando_aprovacao + dia.com_pessoa)} para o time
            </small>
          </li>
        ))}
      </ul>
      {ativo && (
        <Dica
          em={ativo.em}
          titulo={comData(ativo.dia)}
          linhas={ESTADOS.map((e) => ({
            rotulo: e.rotulo.toLowerCase(),
            valor: numero(ativo.dia[e.campo]),
            cor: e.cor,
          }))}
        />
      )}
      <details className="tabela-grafico">
        <summary>Ver os {numero(dias.length)} dias em tabela</summary>
        <div className="rolagem" tabIndex={0} role="group" aria-label="Situação dos casos por dia">
          <table>
            <thead>
              <tr>
                <th scope="col">Dia</th>
                {ESTADOS.map((e) => (
                  <th scope="col" key={e.campo}>
                    {e.rotulo}
                  </th>
                ))}
                <th scope="col">Gasto automático</th>
              </tr>
            </thead>
            <tbody>
              {dias.map((dia) => (
                <tr key={dia.dia}>
                  <th scope="row">{comData(dia)}</th>
                  {ESTADOS.map((e) => (
                    <td key={e.campo}>{numero(dia[e.campo])}</td>
                  ))}
                  <td>{dinheiroInteiro(dia.gasto_sem_aprovacao)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  )
}
