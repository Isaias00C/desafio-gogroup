import type { ReactNode } from 'react'
import { useApi } from '../api.ts'
import AntesDepois from '../componentes/AntesDepois.tsx'
import Barras from '../componentes/Barras.tsx'
import Cartao from '../componentes/Cartao.tsx'
import Consultado from '../componentes/Consultado.tsx'
import Link from '../componentes/Link.tsx'
import Termo from '../componentes/Termo.tsx'
import { dinheiroInteiro, numero, numeroDecimal, plural } from '../formato.ts'
import type { TermoId } from '../glossario.ts'
import type { Pendencias, Resumo } from '../tipos.ts'

const ATALHOS = [
  { href: '?aba=acompanhamento', titulo: 'Acompanhamento' },
  { href: '?aba=liberados', titulo: 'Automático' },
  { href: '?aba=decisoes', titulo: 'Decisões' },
  { href: '?aba=impacto', titulo: 'Impacto' },
  { href: '?aba=causas', titulo: 'Causas' },
]

export default function VisaoGeral() {
  const resumo = useApi<Resumo>('/api/resumo')
  // O botão de "Exceções em aberto" mostra o mesmo total da lista de lá. Só o total interessa aqui.
  const pendencias = useApi<Pendencias>('/api/pendencias?por_pagina=1')
  return (
    <div className="tela">
      <h2 className="titulo-dia">Visão geral</h2>
      <Consultado consulta={resumo} altura="40rem" vazio={(d) => d.total_excecoes === 0}>
        {(dados) => <Conteudo resumo={dados} paraHoje={pendencias.dados?.total} />}
      </Consultado>
      <nav className="atalhos" aria-label="Atalhos">
        {ATALHOS.map((a) => (
          <Link key={a.href} className="botao" href={a.href}>
            {a.titulo}
          </Link>
        ))}
      </nav>
    </div>
  )
}

function Conteudo({ resumo, paraHoje }: { resumo: Resumo; paraHoje?: number }) {
  const { hoje, envio_automatico: envio, automacao } = resumo
  const semEnvio = hoje.recuperavel_nossa_fila
  const comEnvio = envio.recuperavel_hoje
  const mudou = Math.round(comEnvio) !== Math.round(semEnvio)

  return (
    <div className="pilha">
      <p className="chamada">
        {mudou ? (
          <>
            No primeiro dia, a automação (simulada) leva a fila de{' '}
            <strong>{dinheiroInteiro(semEnvio)}</strong> para <strong>{dinheiroInteiro(comEnvio)}</strong>{' '}
            recuperáveis.
          </>
        ) : (
          <>
            No primeiro dia, a fila tem <strong>{dinheiroInteiro(semEnvio)}</strong> recuperáveis, com ou sem
            a automação (simulada).
          </>
        )}
      </p>

      <div className="dupla">
        <Forma
          titulo="Só o time"
          recuperavel={semEnvio}
          tratativas={numero(hoje.pedidos)}
          dias={resumo.dias_de_fila}
          aprovacoes={hoje.requer_aprovacao}
        />
        <Forma
          proposta
          titulo={
            <>
              Time + automação (simulação)
              <Termo id="automacao" />
            </>
          }
          recuperavel={comEnvio}
          tratativas={`${numero(envio.tratativas_hoje)}, com ${plural(envio.enviados, 'mensagem', 'mensagens')} e ${numero(envio.liberados_hoje)} reenvios, refações e reembolsos da IA`}
          dias={envio.dias_de_fila}
          aprovacoes={envio.requer_aprovacao_time}
        />
      </div>

      <p className="nota">
        Estimativa, com mensagens, reenvios, refações e reembolsos simulados.
        {envio.tratativas_hoje > hoje.pedidos &&
          ' Inclui o estoque acumulado, e a diferença é do primeiro dia: o que é automático não é dinheiro a mais, é recuperado mais cedo.'}{' '}
        Ordem de chegada
        <Termo id="ordemChegada" />, sem automação: {dinheiroInteiro(hoje.recuperavel_ordem_chegada)}.
      </p>
      <p>
        <Link className="botao botao-principal" href="?aba=dia">
          {paraHoje ? `Ver os casos de hoje em Exceções em aberto (${numero(paraHoje)})` : 'Abrir Exceções em aberto'}
        </Link>
      </p>

      <Cartao titulo="O que sobra para uma pessoa">
        <AntesDepois {...automacao} />
        <p>
          A IA passou nas travas{' '}
          {plural(automacao.liberados, 'reenvio, refação ou reembolso', 'reenvios, refações e reembolsos')}, com {dinheiroInteiro(automacao.gasto)} de gasto.
        </p>
      </Cartao>

      <div className="dupla">
        <Cartao
          titulo={
            <>
              {envio.enviados === 1 ? 'O envio' : `Os ${numero(envio.enviados)} envios`}, por atraso
              <Termo id="faixaAtraso" />
            </>
          }
          descricao={
            <>
              Dias úteis
              <Termo id="diaUtil" /> de atraso.
            </>
          }
        >
          {envio.enviados === 0 ? (
            <p>Nenhuma mensagem foi enviada.</p>
          ) : (
            <Barras
              medida="envios"
              formatar={numero}
              linhas={envio.por_faixa.map((f) => ({
                id: f.codigo,
                rotulo: f.rotulo,
                valor: f.quantidade,
                cor: `var(--forte-${f.codigo})`,
              }))}
            />
          )}
        </Cartao>

        <Cartao titulo="O que pesa nessa conta">
          <p>
            <strong>
              {numero(hoje.reserva_atraso)} das {plural(hoje.pedidos, 'tratativa', 'tratativas')} do time hoje
            </strong>{' '}
            entraram pelo atraso longo, para não ficarem no fim da fila
            <Termo id="reservaAtraso" />. Custo em valor recuperável:{' '}
            <strong>{dinheiroInteiro(envio.custo_reserva_atraso)}</strong> com automação (simulada) e{' '}
            <strong>{dinheiroInteiro(hoje.custo_reserva_atraso)}</strong> sem.
          </p>
          {envio.para_pessoa > 0 && (
            <p>
              Ficam em acompanhamento automático{' '}
              <strong>{plural(envio.para_pessoa, 'caso que já esperava', 'casos que já esperavam')}</strong>{' '}
              resposta, sem ocupar o time. O valor recuperável deles,{' '}
              <strong>{dinheiroInteiro(envio.recuperavel_em_espera)}</strong>, fica fora da conta com automação
              (simulada).
            </p>
          )}
          <p className="nota">
            Sem automação, a nossa fila fica entre {dinheiroInteiro(resumo.faixa_hoje.minimo)} e{' '}
            {dinheiroInteiro(resumo.faixa_hoje.maximo)}, conforme as premissas
            <Termo id="cenarios" />. <Link href="?aba=impacto#premissas">Ver premissas</Link>
          </p>
        </Cartao>
      </div>

      <Outros resumo={resumo} />
    </div>
  )
}

type PropsForma = {
  titulo: ReactNode
  recuperavel: number
  tratativas: string
  dias: number
  aprovacoes: number
  proposta?: boolean
}

/** Um jeito de trabalhar o primeiro dia. Os dois cartões têm as mesmas linhas, para comparar. */
function Forma({ titulo, recuperavel, tratativas, dias, aprovacoes, proposta }: PropsForma) {
  return (
    <section className={proposta ? 'cartao forma forma-proposta' : 'cartao forma'}>
      <h3>{titulo}</h3>
      <dl>
        <div>
          <dt>
            Valor recuperável
            <Termo id="valorRecuperavel" />
          </dt>
          <dd className="forma-valor">{dinheiroInteiro(recuperavel)}</dd>
          {recuperavel < 0 && <dd className="forma-nota">As ações custam mais do que evitam perder.</dd>}
        </div>
        <div>
          <dt>
            Tratativas
            <Termo id="tratativa" />
          </dt>
          <dd>{tratativas}</dd>
        </div>
        <div>
          <dt>
            Dias de fila
            <Termo id="diasDeFila" />
          </dt>
          <dd>{numeroDecimal(dias)}</dd>
        </div>
        <div>
          <dt>
            Aprovações do time
            <Termo id="precisaAprovacao" />
          </dt>
          <dd>{numero(aprovacoes)}</dd>
        </div>
      </dl>
    </section>
  )
}

function Outros({ resumo }: { resumo: Resumo }) {
  const { hoje, envio_automatico: envio } = resumo
  const itens: [string, string, TermoId?][] = [
    ['Pedidos com exceção', numero(resumo.total_excecoes)],
    ['Alarmes falsos, encerrados em lote', numero(resumo.alarmes_falsos), 'alarmeFalso'],
    ['Em risco na fila toda', dinheiroInteiro(resumo.valor_em_risco), 'valorEmRisco'],
    ['Recuperável estimado na fila toda', dinheiroInteiro(resumo.valor_recuperavel)],
    ['Aprovações do time no 1º dia', numero(envio.requer_aprovacao_time)],
    ['Tempo de pessoa por tratativa, em média', `${numeroDecimal(envio.minutos_por_tratativa)} min`],
    ['Custo das ações, sem automação', dinheiroInteiro(hoje.custo_acoes), 'custoAcao'],
  ]
  return (
    <details className="cartao dobra">
      <summary>Outros números da fila</summary>
      <dl className="linhas linhas-duas">
        {itens.map(([nome, valor, termo]) => (
          <div key={nome}>
            <dt>
              {nome}
              {termo && <Termo id={termo} />}
            </dt>
            <dd>{valor}</dd>
          </div>
        ))}
      </dl>
    </details>
  )
}
