import { useEffect } from 'react'
import { useApi } from '../api.ts'
import Barras from '../componentes/Barras.tsx'
import Cartao from '../componentes/Cartao.tsx'
import Consultado from '../componentes/Consultado.tsx'
import CurvaAcumulada from '../componentes/CurvaAcumulada.tsx'
import { FILAS } from '../componentes/series.ts'
import { diferenca, dinheiroInteiro, numero, plural } from '../formato.ts'
import type { Impacto as Dados, Premissas, Resumo } from '../tipos.ts'
import { aoMudarUrl } from '../url.ts'

const [NOSSA, CHEGADA] = FILAS

export default function Impacto() {
  const resumo = useApi<Resumo>('/api/resumo')
  const impacto = useApi<Dados>('/api/impacto')
  const premissas = useApi<Premissas>('/api/premissas')
  const pronto = !resumo.carregando && !impacto.carregando && !premissas.carregando

  // O link "Ver premissas" só pode rolar depois que tudo acima delas tem a altura final.
  useEffect(() => {
    if (!pronto) return
    const rolar = () => {
      if (window.location.hash === '#premissas') document.getElementById('premissas')?.scrollIntoView()
    }
    rolar()
    return aoMudarUrl(rolar)
  }, [pronto])

  return (
    <div className="pilha">
      <Consultado consulta={impacto} altura="16rem" vazio={(d) => d.comparacao.length === 0}>
        {(dados) => <QuatroFormas comparacao={dados.comparacao} />}
      </Consultado>
      <Consultado consulta={resumo} altura="14rem">
        {(dados) => <Comparacoes hoje={dados.hoje} />}
      </Consultado>
      <Consultado consulta={impacto} altura="40rem" vazio={(d) => d.curva.length === 0}>
        {(dados) => <Graficos dados={dados} />}
      </Consultado>
      <div id="premissas">
        <Consultado consulta={premissas} altura="20rem" vazio={(d) => d.premissas.length === 0}>
          {(dados) => <ListaPremissas premissas={dados.premissas} />}
        </Consultado>
      </div>
    </div>
  )
}

function QuatroFormas({ comparacao }: Pick<Dados, 'comparacao'>) {
  return (
    <section className="cartao">
      <h2>Primeiro dia, em quatro formas de trabalhar</h2>
      <p className="descricao">
        Valor recuperável estimado. De uma linha para a outra, muda a ordem da fila. De uma coluna para a
        outra, entram as mensagens automáticas à transportadora e ao cliente, com envio simulado. O salto
        é só do primeiro dia, quando sai todo o estoque acumulado.
      </p>
      <table className="quatro">
        <thead>
          <tr>
            <th scope="col">Ordem da fila</th>
            <th scope="col">Sem envio automático</th>
            <th scope="col">Com envio automático (simulado)</th>
          </tr>
        </thead>
        <tbody>
          {comparacao.map((linha) => (
            <tr key={linha.ordem}>
              <th scope="row">{linha.rotulo}</th>
              {[linha.sem_envio, linha.com_envio].map((resultado, i) => {
                const proposta = linha.ordem === 'nossa' && i === 1
                return (
                  <td key={i} className={proposta ? 'quatro-proposta' : undefined}>
                    <strong>{dinheiroInteiro(resultado.recuperavel)}</strong>
                    <small>{plural(resultado.tratativas, 'tratativa', 'tratativas')}</small>
                    {proposta && <small>A nossa proposta</small>}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}

function Comparacoes({ hoje }: { hoje: Resumo['hoje'] }) {
  return (
    <div className="grade-cartoes">
      <Cartao
        titulo="Sem depender de premissa"
        descricao={`Sem envio automático: valor pago nos ${numero(hoje.pedidos)} pedidos de hoje, em cada ordem. É só a soma dos pedidos, sem estimativa.`}
      >
        <Barras
          series={[{ ...NOSSA, rotulo: 'valor pago' }]}
          formatar={dinheiroInteiro}
          linhas={[
            { id: 'nossa', rotulo: NOSSA.rotulo, valores: [hoje.valor_pago_nossa_fila] },
            {
              id: 'chegada',
              rotulo: CHEGADA.rotulo,
              valores: [hoje.valor_pago_ordem_chegada],
              cor: CHEGADA.cor,
            },
          ]}
        />
        <p className="conclusao">
          <strong>{diferenca(hoje.valor_pago_nossa_fila - hoje.valor_pago_ordem_chegada)}</strong> na nossa
          fila.
        </p>
      </Cartao>

      <Cartao
        titulo="E se bastasse ordenar por valor pago?"
        descricao="Valor recuperável hoje, sem envio automático. A regra simples trata primeiro os pedidos mais caros."
      >
        <Barras
          series={[{ ...NOSSA, rotulo: 'recuperáveis hoje' }]}
          formatar={dinheiroInteiro}
          linhas={[
            { id: 'nossa', rotulo: NOSSA.rotulo, valores: [hoje.recuperavel_nossa_fila] },
            {
              id: 'valor',
              rotulo: 'Maior valor pago',
              valores: [hoje.recuperavel_por_valor_pago],
              cor: CHEGADA.cor,
            },
            {
              id: 'chegada',
              rotulo: CHEGADA.rotulo,
              valores: [hoje.recuperavel_ordem_chegada],
              cor: CHEGADA.cor,
            },
          ]}
        />
        <p className="conclusao">
          <strong>{diferenca(hoje.recuperavel_nossa_fila - hoje.recuperavel_por_valor_pago)}</strong> na nossa
          fila, comparada com a regra simples.
        </p>
      </Cartao>
    </div>
  )
}

function Graficos({ dados }: { dados: Dados }) {
  return (
    <div className="grade-cartoes">
      <Cartao
        inteiro
        titulo="Valor recuperável acumulado"
        descricao="Quanto se recupera, dia após dia. Linha cheia: com envio automático (simulado). Linhas tracejadas: sem ele."
      >
        <CurvaAcumulada pontos={dados.curva} />
        <p className="conclusao">
          <strong>Como ler:</strong> o envio automático antecipa a recuperação. No último dia, a nossa fila
          chega ao mesmo total com ou sem ele.
        </p>
        <p className="conclusao">
          <strong>Limite desta curva:</strong> ela não considera que os atrasos pioram com a espera. Todos os
          dias usam a situação de hoje.
        </p>
      </Cartao>

      <Cartao
        titulo={`Os ${numero(dados.curva[0].pedidos)} pedidos de hoje, por tipo`}
        descricao="Sem envio automático: que exceções entram no dia em cada ordem de trabalho."
      >
        <Barras
          series={FILAS}
          formatar={numero}
          linhas={dados.hoje_por_tipo
            .toSorted((a, b) => b.nossa_fila - a.nossa_fila || b.ordem_chegada - a.ordem_chegada)
            .map((t) => ({ id: t.tipo, rotulo: t.rotulo, valores: [t.nossa_fila, t.ordem_chegada] }))}
        />
      </Cartao>

      <Cartao
        inteiro
        titulo="E se as premissas mudarem?"
        descricao="Valor recuperável estimado hoje em cada cenário. Negativo quer dizer que as ações custam mais do que evitam."
      >
        <Cenarios cenarios={dados.cenarios} />
      </Cartao>
    </div>
  )
}

const COLUNAS = [
  { campo: 'ordem_chegada', rotulo: 'Ordem de chegada, sem envio' },
  { campo: 'ordem_chegada_com_envio', rotulo: 'Ordem de chegada, com envio (simulado)' },
  { campo: 'nossa_fila', rotulo: 'Nossa fila, sem envio' },
  { campo: 'nossa_fila_com_envio', rotulo: 'Nossa fila, com envio (simulado)' },
] as const

function Cenarios({ cenarios }: Pick<Dados, 'cenarios'>) {
  return (
    <table className="cenarios">
      <thead>
        <tr>
          <th scope="col">Cenário</th>
          {COLUNAS.map((c) => (
            <th scope="col" key={c.campo}>
              {c.rotulo}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {cenarios.map((c) => (
          <tr key={c.nome}>
            <th scope="row">
              {c.nome}
              <small>{c.descricao}</small>
              <small>
                Sem envio, nossa fila contra a chegada: {diferenca(c.ganho)}
              </small>
            </th>
            {COLUNAS.map((coluna) => (
              <td key={coluna.campo} data-rotulo={coluna.rotulo}>
                {dinheiroInteiro(c[coluna.campo])}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

const FONTES = [
  {
    fonte: 'nossa',
    titulo: 'Premissas: estimativas nossas',
    descricao: 'Não vieram nos dados. São as que mais merecem ser questionadas.',
  },
  {
    fonte: 'desafio',
    titulo: 'Premissas: dadas pelo desafio',
    descricao: 'Usadas como foram informadas.',
  },
]

function ListaPremissas({ premissas }: Premissas) {
  return (
    <div className="grade-cartoes">
      {FONTES.map(({ fonte, titulo, descricao }) => (
        <Cartao key={fonte} titulo={titulo} descricao={descricao}>
          <dl className="premissas">
            {premissas
              .filter((p) => p.fonte === fonte)
              .map((p) => (
                <div key={p.codigo}>
                  <dt>{p.rotulo}</dt>
                  <dd>{p.valor}</dd>
                  {p.justificativa && <dd className="premissa-porque">{p.justificativa}</dd>}
                </div>
              ))}
          </dl>
        </Cartao>
      ))}
    </div>
  )
}
