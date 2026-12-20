import type { Consulta } from '../api.ts'
import { dinheiroCurto, numero } from '../formato.ts'
import type { Briefing, Liberados } from '../tipos.ts'
import Consultado from './Consultado.tsx'
import FaixaNumeros, { SemValor } from './FaixaNumeros.tsx'
import FeitoPelaIa from './FeitoPelaIa.tsx'
import Termo from './Termo.tsx'

type Props = { briefing: Consulta<Briefing>; liberados: Consulta<Liberados> }

/** O resumo do dia: o que está em risco e o que o agente já tratou. */
export default function ResumoDia({ briefing, liberados }: Props) {
  const numeros = briefing.dados?.numeros
  const falha: Consulta<unknown> | null = briefing.erro ? briefing : liberados.erro ? liberados : null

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
            id: 'feito',
            rotulo: (
              <>
                Tratado pelo agente
                <Termo id="execucao" />
              </>
            ),
            classe: 'texto-feito',
            valor: <FeitoPelaIa consulta={liberados} />,
            nota:
              liberados.dados?.executados_pela_ia !== undefined &&
              `de ${numero(liberados.dados.total)} que passaram nas travas`,
          },
        ]}
      />
      {falha && <Consultado consulta={falha}>{() => null}</Consultado>}
    </>
  )
}
