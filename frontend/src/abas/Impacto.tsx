import { useEffect, useRef, type ReactNode, type Ref } from 'react'
import { juntar, useApi } from '../api.ts'
import Barras from '../componentes/Barras.tsx'
import Consultado from '../componentes/Consultado.tsx'
import CurvaAcumulada from '../componentes/CurvaAcumulada.tsx'
import Tabela from '../componentes/Tabela.tsx'
import Termo from '../componentes/Termo.tsx'
import { dinheiroComSinal, dinheiroInteiro, numero, plural } from '../formato.ts'
import type { Impacto as Dados, PontoCurva, Premissas, Resumo } from '../tipos.ts'
import { aoMudarUrl } from '../url.ts'

export default function Impacto() {
  const consulta = juntar(useApi<Resumo>('/api/resumo'), useApi<Dados>('/api/impacto'))
  return (
    <div className="tela">
      <h2 className="titulo-dia">Impacto</h2>
      <Consultado
        consulta={consulta}
        altura="40rem"
        vazio={([, d]) => d.comparacao.length === 0 || d.curva.length === 0 || d.cenarios.length === 0}
      >
        {([resumo, impacto]) => <Perguntas hoje={resumo.hoje} dados={impacto} />}
      </Consultado>
    </div>
  )
}

function Perguntas({ hoje, dados }: { hoje: Resumo['hoje']; dados: Dados }) {
  return (
    <div className="pilha">
      <PrimeiroDia comparacao={dados.comparacao} />
      <ContraChegada hoje={hoje} porTipo={dados.hoje_por_tipo} />
      <ContraValorPago hoje={hoje} />
      <Quando pontos={dados.curva} />
      <SePremissas cenarios={dados.cenarios} />
    </div>
  )
}

type PerguntaProps = {
  pergunta: string
  resposta: string
  explicacao: string
  aberta?: boolean
  id?: string
  referencia?: Ref<HTMLDetailsElement>
  children: ReactNode
}

/** Uma pergunta com a resposta à vista. O detalhe abre no clique. */
function Pergunta({ pergunta, resposta, explicacao, aberta, id, referencia, children }: PerguntaProps) {
  return (
    <details className="cartao dobra pergunta" open={aberta} id={id} ref={referencia}>
      <summary>
        <span className="pergunta-linha">
          <h3>{pergunta}</h3>
          <strong>{resposta}</strong>
        </span>
        <small>{explicacao}</small>
      </summary>
      <div className="dobra-corpo">{children}</div>
    </details>
  )
}

function PrimeiroDia({ comparacao }: Pick<Dados, 'comparacao'>) {
  const nossa = comparacao.find((l) => l.ordem === 'nossa')
  if (!nossa) return null
  const proposta = nossa.com_envio.recuperavel
  const todos = comparacao.flatMap((l) => [l.sem_envio.recuperavel, l.com_envio.recuperavel])
  const maior = proposta >= Math.max(...todos)

  return (
    <Pergunta
      aberta
      pergunta="Quanto se recupera no primeiro dia?"
      resposta={dinheiroInteiro(proposta)}
      explicacao="Nossa fila com automação (simulada). Estimativa."
    >
      <table className="quatro">
        <thead>
          <tr>
            <th scope="col">Ordem da fila</th>
            <th scope="col">Sem automação</th>
            <th scope="col">Com automação (simulada)</th>
          </tr>
        </thead>
        <tbody>
          {comparacao.map((linha) => (
            <tr key={linha.ordem}>
              <th scope="row">{linha.rotulo}</th>
              {[linha.sem_envio, linha.com_envio].map((resultado, i) => {
                const nossaProposta = linha.ordem === 'nossa' && i === 1
                return (
                  <td key={i}>
                    <span className={nossaProposta ? 'quatro-valor quatro-destaque' : 'quatro-valor'}>
                      {dinheiroInteiro(resultado.recuperavel)}
                    </span>
                    <small>{plural(resultado.tratativas, 'tratativa', 'tratativas')}</small>
                    {nossaProposta && (
                      <span className="etiqueta etiqueta-valor etiqueta-quebra">
                        {maior ? 'Nossa proposta' : 'Nossa proposta, que não é o maior valor'}
                      </span>
                    )}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="nota">
        Valor recuperável
        <Termo id="valorRecuperavel" /> estimado. De uma linha para a outra muda a ordem: a de chegada
        <Termo id="ordemChegada" /> ou a nossa, por valor com reserva para atrasos longos
        <Termo id="reservaAtraso" />. De uma coluna para a outra entram as mensagens e os reenvios e refações
        automáticos de hoje
        <Termo id="automacao" />. Cada quadro conta as tratativas
        <Termo id="tratativa" /> do primeiro dia, quando sai todo o estoque de mensagens acumulado. O que sai
        sozinho não é dinheiro a mais: é recuperado mais cedo. O valor de quem já esperava resposta fica fora da
        coluna com automação.
      </p>
    </Pergunta>
  )
}

function ContraChegada({ hoje, porTipo }: { hoje: Resumo['hoje']; porTipo: Dados['hoje_por_tipo'] }) {
  const { recuperavel_nossa_fila: nossa, recuperavel_ordem_chegada: chegada } = hoje
  const diferenca = Math.round(nossa - chegada)
  const veredito = diferenca > 0 ? 'Sim' : diferenca < 0 ? 'Não' : 'Dá no mesmo'
  return (
    <Pergunta
      pergunta="A nossa ordem é melhor que a de chegada?"
      resposta={diferenca === 0 ? 'Empate' : dinheiroComSinal(nossa - chegada)}
      explicacao={`${veredito}. Sem automação: ${dinheiroInteiro(nossa)} na nossa ordem contra ${dinheiroInteiro(chegada)} na de chegada.`}
    >
      <Barras
        medida="em valor pago"
        formatar={dinheiroInteiro}
        linhas={[
          { id: 'nossa', rotulo: 'Nossa fila', valor: hoje.valor_pago_nossa_fila, cor: 'var(--recuperavel)' },
          { id: 'chegada', rotulo: 'Ordem de chegada', valor: hoje.valor_pago_ordem_chegada, cor: 'var(--neutra)' },
        ]}
      />
      <p className="nota">Valor pago nos {numero(hoje.pedidos)} pedidos de hoje: não depende de premissa.</p>
      <Tabela
        nome="Pedidos de hoje por tipo, sem automação"
        itens={porTipo.toSorted((a, b) => b.nossa_fila - a.nossa_fila || b.ordem_chegada - a.ordem_chegada)}
        chave={(t) => t.tipo}
        colunas={[
          { id: 'tipo', titulo: 'Tipo de exceção', celula: (t) => t.rotulo },
          { id: 'nossa', titulo: 'Nossa fila', numerica: true, celula: (t) => numero(t.nossa_fila) },
          {
            id: 'chegada',
            titulo: 'Ordem de chegada',
            numerica: true,
            celula: (t) => numero(t.ordem_chegada),
          },
        ]}
      />
    </Pergunta>
  )
}

function ContraValorPago({ hoje }: { hoje: Resumo['hoje'] }) {
  const { recuperavel_nossa_fila: nossa, recuperavel_por_valor_pago: porValor } = hoje
  const diferenca = Math.round(nossa - porValor)
  const comparacao = diferenca > 0 ? 'recupera mais que a' : diferenca < 0 ? 'recupera menos que a' : 'empata com a'
  return (
    <Pergunta
      pergunta="Não bastava ordenar pelo valor pago?"
      resposta={diferenca === 0 ? 'Empate' : dinheiroComSinal(nossa - porValor)}
      explicacao={`A nossa fila ${comparacao} regra simples, sem automação.`}
    >
      <Barras
        medida="recuperáveis hoje"
        formatar={dinheiroInteiro}
        cor="var(--neutra)"
        linhas={[
          { id: 'nossa', rotulo: 'Nossa fila', valor: nossa, cor: 'var(--recuperavel)' },
          { id: 'valor', rotulo: 'Maior valor pago primeiro', valor: porValor },
          { id: 'chegada', rotulo: 'Ordem de chegada', valor: hoje.recuperavel_ordem_chegada },
        ]}
      />
      <p className="nota">A regra simples trata primeiro os pedidos mais caros.</p>
    </Pergunta>
  )
}

/**
 * Compara em que dia cada série chega ao total que a nossa fila tem no fim sem envio.
 * Só lê os pontos da curva.
 */
function respostaQuando(pontos: PontoCurva[]) {
  const fim = pontos[pontos.length - 1]
  const semEnvio = fim.nossa_fila
  const comEnvio = fim.nossa_fila_com_envio
  const totais =
    Math.round(semEnvio) === Math.round(comEnvio)
      ? `O total no fim é o mesmo, ${dinheiroInteiro(semEnvio)}.`
      : `No fim: ${dinheiroInteiro(comEnvio)} com automação e ${dinheiroInteiro(semEnvio)} sem.`

  // Com meio real de folga, para os centavos não mudarem o dia.
  const chega = (campo: 'nossa_fila' | 'nossa_fila_com_envio') =>
    pontos.find((p) => p[campo] >= semEnvio - 0.5)?.dia
  const com = chega('nossa_fila_com_envio')
  const sem = chega('nossa_fila')
  if (semEnvio <= 0 || com === undefined || sem === undefined) {
    return { resposta: 'Veja a curva', explicacao: totais, cedo: false }
  }
  const resposta = com < sem ? 'Mais cedo' : com > sem ? 'Mais tarde' : 'No mesmo dia'
  const explicacao = `Com automação (simulada), a fila chega a ${dinheiroInteiro(semEnvio)} no ${numero(com)}º dia; sem, no ${numero(sem)}º. ${totais}`
  return { resposta, explicacao, cedo: com < sem }
}

function Quando({ pontos }: { pontos: PontoCurva[] }) {
  const { resposta, explicacao, cedo } = respostaQuando(pontos)
  const fim = pontos[pontos.length - 1]
  const cai = pontos.some(
    (p) => p.nossa_fila > fim.nossa_fila + 0.5 || p.nossa_fila_com_envio > fim.nossa_fila_com_envio + 0.5,
  )
  return (
    <Pergunta pergunta="Quando o dinheiro volta?" resposta={resposta} explicacao={explicacao}>
      <CurvaAcumulada pontos={pontos} />
      <p className="nota">
        {cedo && 'A automação antecipa a recuperação: o que sai sozinho não é dinheiro a mais, só chega mais cedo. '}
        {Math.abs(fim.nossa_fila_com_envio - fim.nossa_fila) > 0.5 &&
          'No fim, os totais diferem porque, com automação, ficam de fora o que não compensa enviar e o valor de quem já esperava resposta. '}
        {cai && 'A curva cai quando entram pedidos em que a ação custa mais do que evita. '}A curva não
        considera que o atraso piora com a espera: todos os dias usam a situação de hoje.
      </p>
    </Pergunta>
  )
}

const COLUNAS_CENARIOS = [
  { campo: 'ordem_chegada', titulo: 'Chegada, sem automação' },
  { campo: 'ordem_chegada_com_envio', titulo: 'Chegada, com automação' },
  { campo: 'nossa_fila', titulo: 'Nossa, sem automação' },
  { campo: 'nossa_fila_com_envio', titulo: 'Nossa, com automação' },
] as const

function SePremissas({ cenarios }: Pick<Dados, 'cenarios'>) {
  const consulta = useApi<Premissas>('/api/premissas')
  const referencia = useRef<HTMLDetailsElement>(null)
  const carregadas = consulta.dados !== undefined

  // O link "Ver premissas" abre esta pergunta e rola até ela, de novo quando a lista chega e a página cresce.
  useEffect(() => {
    const abrir = () => {
      if (window.location.hash !== '#premissas' || !referencia.current) return
      referencia.current.open = true
      referencia.current.scrollIntoView()
    }
    abrir()
    return aoMudarUrl(abrir)
  }, [carregadas])

  const valores = cenarios.map((c) => c.nossa_fila_com_envio)
  const menor = Math.min(...valores)
  const maior = Math.max(...valores)
  const negativo = cenarios.some((c) => COLUNAS_CENARIOS.some((col) => c[col.campo] < 0))

  return (
    <Pergunta
      id="premissas"
      referencia={referencia}
      pergunta="E se as premissas estiverem erradas?"
      resposta={
        menor === maior ? dinheiroInteiro(menor) : `${dinheiroInteiro(menor)} a ${dinheiroInteiro(maior)}`
      }
      explicacao="Nossa fila com automação (simulada), do menor ao maior cenário."
    >
      <Tabela
        nome="Valor recuperável no primeiro dia por cenário"
        itens={cenarios}
        chave={(c) => c.nome}
        colunas={[
          { id: 'cenario', titulo: 'Cenário', celula: (c) => c.nome },
          ...COLUNAS_CENARIOS.map(({ campo, titulo }) => ({
            id: campo,
            titulo,
            numerica: true,
            celula: (c: Dados['cenarios'][number]) => dinheiroInteiro(c[campo]),
          })),
        ]}
      />
      <p className="nota">
        Valor recuperável no primeiro dia em cada cenário
        <Termo id="cenarios" />.{negativo && ' Negativo quer dizer que as ações custam mais do que evitam.'}
      </p>
      <Consultado consulta={consulta} altura="12rem" vazio={(d) => d.premissas.length === 0}>
        {(dados) => <ListaPremissas premissas={dados.premissas} />}
      </Consultado>
    </Pergunta>
  )
}

const FONTES = [
  { fonte: 'nossa', titulo: 'Estimativas nossas' },
  { fonte: 'desafio', titulo: 'Dadas pelo desafio' },
]

function ListaPremissas({ premissas }: Premissas) {
  return (
    <div className="dupla">
      {FONTES.map(({ fonte, titulo }) => (
        <div key={fonte}>
          <h4>{titulo}</h4>
          <dl className="linhas premissas">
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
        </div>
      ))}
    </div>
  )
}
