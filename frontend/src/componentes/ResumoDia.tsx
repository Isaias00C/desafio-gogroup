import type { Consulta } from '../api.ts'
import { dinheiroCurto, plural } from '../formato.ts'
import type { Briefing, Pendencias } from '../tipos.ts'
import Consultado from './Consultado.tsx'
import FaixaNumeros, { SemValor } from './FaixaNumeros.tsx'
import Termo from './Termo.tsx'

type Props = { briefing: Consulta<Briefing>; pendencias: Consulta<Pendencias> }

/** Os três números do dia. O erro de `pendencias` aparece na lista, logo abaixo. */
export default function ResumoDia({ briefing, pendencias }: Props) {
  const numeros = briefing.dados?.numeros
  const hoje = pendencias.dados?.total

  return (
    <>
      <FaixaNumeros
        itens={[
          {
            id: 'risco',
            rotulo: (
              <>
                Em risco
                <Termo id="valorEmRisco" />
              </>
            ),
            valor: numeros ? (
              <>
                {dinheiroCurto(numeros.risco.perda_esperada)} <small>(todas as exceções)</small>
              </>
            ) : (
              <SemValor consulta={briefing} />
            ),
          },
          {
            id: 'fazer',
            rotulo: 'Para fazer',
            valor: hoje === undefined ? <SemValor consulta={pendencias} /> : plural(hoje, 'caso', 'casos'),
          },
          {
            id: 'feito',
            rotulo: 'Já feito pelo agente',
            classe: 'texto-feito',
            valor: numeros ? (
              <>
                {plural(numeros.feito.resolvidos, 'resolvido', 'resolvidos')}{' '}
                <small>
                  (simulação)
                  <Termo id="simulacao" />
                </small>
              </>
            ) : (
              <SemValor consulta={briefing} />
            ),
          },
        ]}
      />
      {briefing.erro && <Consultado consulta={briefing}>{() => null}</Consultado>}
    </>
  )
}
