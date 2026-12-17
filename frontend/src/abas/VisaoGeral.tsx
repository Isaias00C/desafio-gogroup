import { useApi } from '../api.ts'
import Barras from '../componentes/Barras.tsx'
import Cartao from '../componentes/Cartao.tsx'
import Consultado from '../componentes/Consultado.tsx'
import { FAIXAS } from '../componentes/faixas.ts'
import Link from '../componentes/Link.tsx'
import { FILAS, QUANTIDADE } from '../componentes/series.ts'
import { diferenca, dinheiroInteiro, numero, numeroDecimal } from '../formato.ts'
import type { Envios, Resumo } from '../tipos.ts'

const ATALHOS = [
  { href: '?aba=excecoes', titulo: 'Exceções', texto: 'A lista de hoje e o porquê de cada pedido' },
  { href: '?aba=resolucao', titulo: 'Em resolução', texto: 'Mensagens enviadas e o que ficou para uma pessoa' },
  { href: '?aba=decisoes', titulo: 'Decisões', texto: 'O que se decidiu fazer e quem decidiu' },
  { href: '?aba=impacto', titulo: 'Impacto', texto: 'Comparações, cenários e premissas' },
  { href: '?aba=causas', titulo: 'Causas', texto: 'O que mudar no processo' },
]

export default function VisaoGeral() {
  const resumo = useApi<Resumo>('/api/resumo')
  // Só a distribuição por faixa interessa aqui, por isso um item por página.
  const resolucao = useApi<Envios>('/api/envios?situacao=enviado&pagina=1&por_pagina=1')
  return (
    <div className="pilha">
      <Consultado consulta={resumo} altura="30rem">
        {(dados) => <Numeros resumo={dados} />}
      </Consultado>
      <div className="grade-cartoes">
        <Consultado consulta={resumo} altura="18rem">
          {(dados) => <Cenarios resumo={dados} />}
        </Consultado>
        <Consultado consulta={resolucao} altura="18rem">
          {(dados) => <PorAtraso dados={dados} />}
        </Consultado>
      </div>
      <Consultado consulta={resumo} altura="6rem">
        {(dados) => <Secundarios resumo={dados} />}
      </Consultado>
      <nav aria-label="Atalhos">
        <ul className="atalhos">
          {ATALHOS.map((a) => (
            <li key={a.href}>
              <Link href={a.href}>{a.titulo}</Link>
              <small>{a.texto}</small>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  )
}

function Numeros({ resumo }: { resumo: Resumo }) {
  const { hoje, envio_automatico: envio } = resumo
  return (
    <div className="visao-numeros">
      <section className="cartao heroi" aria-labelledby="titulo-heroi">
        <h2 id="titulo-heroi">Recuperável estimado no primeiro dia</h2>
        <p className="destaque-valor">{dinheiroInteiro(envio.recuperavel_hoje)}</p>
        {envio.recuperavel_hoje < 0 && <p>As ações custam mais do que evitam perder.</p>}
        <p className="descricao">
          Estimativa, com envio simulado. Inclui o estoque acumulado: o salto é só do primeiro dia.
        </p>
        <p>
          <Link className="botao botao-principal" href="?aba=excecoes">
            Ver os {numero(hoje.pedidos)} de hoje
          </Link>
        </p>
      </section>
      <dl className="indicadores">
        <div className="cartao">
          <dt>Tratativas no primeiro dia</dt>
          <dd className="numero-valor">{numero(envio.tratativas_hoje)}</dd>
          <dd className="numero-nota">
            <strong>{numero(envio.enviados)}</strong> automáticas (simuladas) e{' '}
            <strong>{numero(hoje.pedidos)}</strong> do time
          </dd>
        </div>
        <div className="cartao">
          <dt>Precisam de uma pessoa</dt>
          <dd className="numero-valor">{numero(envio.para_pessoa)}</dd>
          <dd className="numero-nota">
            <Link href="?aba=resolucao&situacao=pessoa">Ver os motivos</Link>
          </dd>
        </div>
        <div className="cartao">
          <dt>Dias de fila</dt>
          <dd className="numero-valor">{numeroDecimal(envio.dias_de_fila)}</dd>
          <dd className="numero-nota">Sem envio automático, {numeroDecimal(resumo.dias_de_fila)}</dd>
        </div>
      </dl>
    </div>
  )
}

function Cenarios({ resumo }: { resumo: Resumo }) {
  const { hoje, faixa_hoje: faixa, envio_automatico: envio } = resumo
  const [nossa, chegada] = FILAS
  return (
    <Cartao titulo="Primeiro dia, em três cenários" descricao="Valor recuperável estimado.">
      <Barras
        series={[{ ...nossa, rotulo: 'recuperáveis' }]}
        formatar={dinheiroInteiro}
        linhas={[
          { id: 'com-envio', rotulo: 'Nossa fila, com envio', valores: [envio.recuperavel_hoje] },
          {
            id: 'nossa',
            rotulo: 'Nossa fila, sem envio',
            valores: [hoje.recuperavel_nossa_fila],
            cor: 'color-mix(in srgb, var(--recuperavel) 55%, var(--superficie))',
          },
          {
            id: 'chegada',
            rotulo: 'Ordem de chegada, sem envio',
            valores: [hoje.recuperavel_ordem_chegada],
            cor: chegada.cor,
          },
        ]}
      />
      <p className="conclusao">
        Com envio: <strong>{diferenca(envio.ganho_sobre_sem_envio)}</strong> que a nossa fila sem ele.
      </p>
      <p className="descricao">
        Sem envio, a nossa fila fica entre {dinheiroInteiro(faixa.minimo)} e {dinheiroInteiro(faixa.maximo)},
        conforme as premissas. <Link href="?aba=impacto#premissas">Ver premissas</Link>
      </p>
    </Cartao>
  )
}

function PorAtraso({ dados }: { dados: Envios }) {
  return (
    <Cartao titulo="Em resolução, por atraso" descricao="Pedidos com mensagem enviada (simulada).">
      {dados.enviados === 0 ? (
        <p>Nenhuma mensagem foi enviada.</p>
      ) : (
        <Barras
          series={[QUANTIDADE]}
          formatar={numero}
          linhas={FAIXAS.map((f) => ({
            id: f.codigo,
            rotulo: f.rotulo,
            link: `?aba=resolucao&faixa=${f.codigo}`,
            valores: [dados.por_faixa.find((p) => p.codigo === f.codigo)?.quantidade ?? 0],
            cor: `var(--forte-${f.codigo})`,
          }))}
        />
      )}
    </Cartao>
  )
}

function Secundarios({ resumo }: { resumo: Resumo }) {
  const { hoje, envio_automatico: envio } = resumo
  const itens = [
    ['Pedidos com exceção', numero(resumo.total_excecoes)],
    ['Alarmes falsos, encerrados em lote', numero(resumo.alarmes_falsos)],
    ['Em risco na fila toda', dinheiroInteiro(resumo.valor_em_risco)],
    ['Recuperável estimado na fila toda', dinheiroInteiro(resumo.valor_recuperavel)],
    ['Aprovações do time no primeiro dia', numero(envio.requer_aprovacao_time)],
    ['Tempo de pessoa por tratativa, em média', `${numeroDecimal(envio.minutos_por_tratativa)} min`],
    ['Custo das ações, sem envio', dinheiroInteiro(hoje.custo_acoes)],
  ]
  return (
    <dl className="secundarios">
      {itens.map(([nome, valor]) => (
        <div key={nome}>
          <dt>{nome}</dt>
          <dd>{valor}</dd>
        </div>
      ))}
    </dl>
  )
}
