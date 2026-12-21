import { useApi } from '../api.ts'
import { dataHora, dinheiroInteiro, numero, plural } from '../formato.ts'
import type { PlanoDoDia as Dados } from '../tipos.ts'

/** O plano que o agente montou para a lista de hoje. Sem plano, ou se ele não carregar, a lista basta. */
export default function PlanoDoDia() {
  const { dados } = useApi<Dados>('/api/plano')
  if (!dados?.plano) return null
  const { plano, reserva_atraso } = dados
  const diferenca = plano.recuperavel - plano.recuperavel_padrao

  return (
    <section className="cartao plano-dia" aria-labelledby="titulo-plano">
      <h3 id="titulo-plano">Plano do dia do agente</h3>
      <p>{plano.resumo}</p>
      <details className="recolhido">
        <summary>Ver a divisão das vagas</summary>
        <ol>
          {reserva_atraso > 0 && (
            <li>
              <strong>Atrasos longos: {plural(reserva_atraso, 'vaga', 'vagas')}.</strong> Reserva fixa do sistema.
            </li>
          )}
          {plano.frentes.map((f) => (
            <li key={f.grupo}>
              <strong>
                {f.rotulo}: {plural(f.vagas, 'vaga', 'vagas')}.
              </strong>{' '}
              {f.motivo}
            </li>
          ))}
        </ol>
        <p>
          O dia recupera {dinheiroInteiro(plano.recuperavel)}. A ordem padrão recuperaria{' '}
          {dinheiroInteiro(plano.recuperavel_padrao)}
          {Math.abs(diferenca) >= 1 && ` (${dinheiroInteiro(Math.abs(diferenca))} a ${diferenca > 0 ? 'menos' : 'mais'})`}.
        </p>
      </details>
      <small>
        A divisão e os motivos são da IA; os valores são do código. Montado em {dataHora(plano.feito_em)}, depois de testar{' '}
        {numero(plano.simulacoes)} {plano.simulacoes === 1 ? 'divisão' : 'divisões'}.
      </small>
    </section>
  )
}
