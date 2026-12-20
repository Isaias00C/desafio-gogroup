import { useApi } from '../api.ts'
import Cartao from '../componentes/Cartao.tsx'
import Consultado from '../componentes/Consultado.tsx'
import FeitoPelaIa from '../componentes/FeitoPelaIa.tsx'
import Link from '../componentes/Link.tsx'
import OrigemBriefing from '../componentes/OrigemBriefing.tsx'
import Termo from '../componentes/Termo.tsx'
import { dinheiroInteiro, numero, numeroDecimal, plural } from '../formato.ts'
import { useLiberadosHoje } from '../liberadosHoje.ts'
import type { Briefing } from '../tipos.ts'

export default function BriefingGestao() {
  const consulta = useApi<Briefing>('/api/briefing')
  return (
    <Consultado consulta={consulta} altura="30rem" vazio={(d) => d.gestao.length === 0}>
      {(dados) => <Painel briefing={dados} />}
    </Consultado>
  )
}

/** Três perguntas, três blocos: o que está em risco, o que há para fazer e o que já foi feito. */
function Painel({ briefing }: { briefing: Briefing }) {
  const { risco, fazer, feito } = briefing.numeros
  const maior = Math.max(...risco.gargalos.map((g) => g.valor_em_risco), 1)
  const liberadosHoje = useLiberadosHoje()
  return (
    <div className="pilha">
      <div>
        <h2>
          Briefing de hoje
          <Termo id="briefing" />
        </h2>
        <p className="destaque texto-livre">{briefing.gestao[0]?.resposta}</p>
      </div>

      <div className="blocos">
        <section className="cartao bloco">
          <h3>O que está em risco</h3>
          <p>
            <span className="numero-grande">{dinheiroInteiro(risco.perda_esperada)}</span>
            de perda esperada sem tratativa
          </p>
          <p>
            <strong>{plural(risco.atrasados_longos, 'pedido pago', 'pedidos pagos')}</strong> sem entrega, com mais
            de {risco.atraso_acima_de} dias úteis de atraso.
          </p>
          <p className="descricao">
            São {numero(risco.excecoes)} exceções. Com a automação (simulada), o que precisa de uma pessoa leva{' '}
            {numeroDecimal(risco.dias_de_fila)} dias úteis, a {numero(risco.capacidade_dia)} por dia.
          </p>
        </section>

        <section className="cartao bloco">
          <h3>O que há para fazer</h3>
          <p>
            <span className="numero-grande">{numero(fazer.hoje)}</span>
            {fazer.hoje === 1 ? 'caso depende' : 'casos dependem'} de uma pessoa hoje
          </p>
          {fazer.hoje > 0 && (
            <>
              <p className="parte" aria-hidden="true">
                <span style={{ flex: fazer.aprovar }} />
                <span style={{ flex: fazer.assumir }} />
              </p>
              <p className="parte-legenda">
                <span>{numero(fazer.aprovar)} para aprovar</span>
                <span>
                  {numero(fazer.assumir)} para tratar
                  <Termo id="aprovarTratar" />
                </span>
              </p>
            </>
          )}
          <p className="descricao">
            Na simulação, mais {numero(feito.aguardando_aprovacao)} esperam aprovação e {numero(feito.com_pessoa)}{' '}
            estão com uma pessoa.
          </p>
        </section>

        <section className="cartao bloco">
          <h3>O que já foi feito</h3>
          <p>
            <span className="numero-grande">
              <FeitoPelaIa consulta={liberadosHoje} />
            </span>
            com reenvio, refação ou reembolso executado pela IA hoje
            <Termo id="execucao" />
          </p>
          {liberadosHoje.erro && <Consultado consulta={liberadosHoje}>{() => null}</Consultado>}
          <p>
            Passou nas travas hoje:{' '}
            <strong>{plural(feito.liberados, 'reenvio, refação ou reembolso', 'reenvios, refações e reembolsos')}</strong>, com{' '}
            {dinheiroInteiro(feito.gasto_liberado)} de gasto
            <Termo id="liberado" />.
          </p>
          <p className="descricao">
            Na simulação
            <Termo id="simulacao" /> de {numero(feito.dias)} dias úteis:
          </p>
          <dl className="trio">
            <div>
              <dt>mensagens automáticas</dt>
              <dd>{numero(feito.mensagens)}</dd>
            </div>
            <div>
              <dt>casos acompanhados</dt>
              <dd>{numero(feito.acompanhados)}</dd>
            </div>
            <div>
              <dt>casos resolvidos</dt>
              <dd>{numero(feito.resolvidos)}</dd>
            </div>
          </dl>
          <p className="ligacoes">
            <Link href="?aba=acompanhamento">Ver dia a dia</Link>
            <Link href="?aba=liberados">Ver o que a IA faz sem aprovação</Link>
          </p>
        </section>
      </div>

      {risco.gargalos.length > 0 && (
        <Cartao
          titulo="Onde o risco se concentra"
          descricao="Perda esperada por causa. É concentração de casos, não prova de causa."
        >
          <ol className="gargalos">
            {risco.gargalos.map((g) => (
              <li key={g.titulo}>
                <span>
                  {g.titulo}
                  <span className="gargalo-casos">
                    {numero(g.casos)} de {numero(g.total)} casos
                  </span>
                </span>
                <strong>{dinheiroInteiro(g.valor_em_risco)}</strong>
                <span
                  className="barra-risco"
                  aria-hidden="true"
                  style={{ width: `${(g.valor_em_risco / maior) * 100}%` }}
                />
              </li>
            ))}
          </ol>
        </Cartao>
      )}

      <OrigemBriefing briefing={briefing} />
      {briefing.qualidade.length > 0 && (
        <details className="origem">
          <summary>Problemas encontrados nos dados ({briefing.qualidade.length})</summary>
          <ul className="lista">
            {briefing.qualidade.map((frase) => (
              <li key={frase}>{frase}</li>
            ))}
          </ul>
        </details>
      )}
    </div>
  )
}
