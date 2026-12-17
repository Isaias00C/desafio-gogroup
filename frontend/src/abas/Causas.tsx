import { useApi } from '../api.ts'
import Barras from '../componentes/Barras.tsx'
import Cartao from '../componentes/Cartao.tsx'
import Consultado from '../componentes/Consultado.tsx'
import { EM_RISCO } from '../componentes/series.ts'
import { dinheiroInteiro, numero, percentual, plural } from '../formato.ts'
import type { Causa, Causas as Dados } from '../tipos.ts'

// O que sobra dos tipos que têm causa de processo. Não é uma causa, então fica à parte.
const SOBRA = 'fora_dos_padroes'

export default function Causas() {
  const consulta = useApi<Dados>('/api/causas')
  return (
    <Consultado consulta={consulta} altura="40rem" vazio={(d) => d.causas.length === 0}>
      {(dados) => <Conteudo dados={dados} />}
    </Consultado>
  )
}

function Conteudo({ dados }: { dados: Dados }) {
  const causas = dados.causas
    .filter((c) => c.codigo !== SOBRA)
    .toSorted((a, b) => b.valor_em_risco - a.valor_em_risco)
  const processo = causas.filter((c) => c.tratamento === 'processo')
  const casoACaso = causas.filter((c) => c.tratamento === 'caso_a_caso')
  const sobra = dados.causas.find((c) => c.codigo === SOBRA)

  return (
    <div className="grade-cartoes">
      <Cartao
        inteiro
        titulo="Exigem mudar o processo"
        descricao="Tratar pedido a pedido não basta: enquanto a origem não mudar, novas exceções chegam."
      >
        <ResumoGrupo grupo={dados.resumo.processo} />
        <Barras
          series={[{ ...EM_RISCO, rotulo: 'em risco se ninguém tratar' }]}
          formatar={dinheiroInteiro}
          linhas={processo.map((c) => ({
            id: c.codigo,
            rotulo: c.titulo,
            valores: [c.valor_em_risco],
            extra: [{ rotulo: c.casos === 1 ? 'pedido' : 'pedidos', valor: numero(c.casos) }],
          }))}
        />
        {processo.map((causa) => (
          <CausaItem key={causa.codigo} causa={causa} />
        ))}
      </Cartao>

      <Cartao
        inteiro
        titulo="Resolvem-se caso a caso"
        descricao="Os dados não apontam uma origem única para corrigir. O caminho é tratar cada pedido."
      >
        <ResumoGrupo grupo={dados.resumo.caso_a_caso} />
        {casoACaso.map((causa) => (
          <CausaItem key={causa.codigo} causa={causa} />
        ))}
        {sobra && (
          <p className="sobra descricao">
            O total acima inclui {plural(sobra.casos, 'pedido', 'pedidos')} (
            {dinheiroInteiro(sobra.valor_em_risco)} em risco) de tipos que têm causa de processo, mas não
            seguem o padrão dela. É o que sobra, não uma causa.
          </p>
        )}
      </Cartao>
    </div>
  )
}

function ResumoGrupo({ grupo }: { grupo: Dados['resumo']['processo'] }) {
  return (
    <p className="grupo-resumo">
      <strong>{plural(grupo.quantidade, 'pedido', 'pedidos')}</strong>
      <strong>{dinheiroInteiro(grupo.valor_em_risco)} em risco</strong>
    </p>
  )
}

function CausaItem({ causa }: { causa: Causa }) {
  // Quando a causa abrange todos os casos do tipo, não há concentração para mostrar.
  const concentrada = causa.casos < causa.total
  return (
    <article className="causa">
      <div>
        <h3>{causa.titulo}</h3>
        <p className="descricao">{causa.excecao}</p>
        {concentrada ? (
          <>
            <div className="medidor" aria-hidden="true">
              <span style={{ width: `${causa.percentual}%` }} />
            </div>
            <p>
              <strong>{percentual(causa.percentual)}</strong> dos casos ({numero(causa.casos)} de{' '}
              {numero(causa.total)})
            </p>
          </>
        ) : (
          <p>{plural(causa.casos, 'caso', 'casos')}</p>
        )}
      </div>
      <dl>
        <div>
          <dt>Em risco</dt>
          <dd>{dinheiroInteiro(causa.valor_em_risco)}</dd>
        </div>
        <div>
          <dt>O que fazer</dt>
          <dd>{causa.acao}</dd>
        </div>
        <div>
          <dt>Responsável</dt>
          <dd>{causa.responsavel}</dd>
        </div>
      </dl>
    </article>
  )
}
