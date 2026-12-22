import { useApi } from '../api.ts'
import Consultado from '../componentes/Consultado.tsx'
import FaixaNumeros from '../componentes/FaixaNumeros.tsx'
import Tabela from '../componentes/Tabela.tsx'
import Termo from '../componentes/Termo.tsx'
import { dataHora, dinheiroInteiro, numero, percentual, plural } from '../formato.ts'
import type { Causa, Causas as Dados } from '../tipos.ts'

export default function Causas() {
  const consulta = useApi<Dados>('/api/causas')
  return (
    <div className="tela">
      <h2 className="titulo-dia">Causas de exceção</h2>
      <Consultado consulta={consulta} altura="40rem">
        {(dados) => <Conteudo dados={dados} />}
      </Consultado>
    </div>
  )
}

function Conteudo({ dados }: { dados: Dados }) {
  const { causas, resumo, investigacao, prazo_errado: prazo } = dados
  const maior = causas[0]

  return (
    <div className="pilha">
      <p className="alerta">
        <strong>Concentração de casos não é taxa de falha.</strong> Os dados não têm o total de pedidos da
        operação, então não dá para saber quem falha mais em proporção.
      </p>

      {causas.length === 0 ? (
        <p className="aviso">
          {investigacao
            ? 'O agente não encontrou uma causa que se concentre o bastante nos dados de hoje.'
            : 'O agente ainda não investigou as causas. Elas aparecem aqui depois da próxima rodada dele.'}
        </p>
      ) : (
        <>
          <FaixaNumeros
            itens={[
              {
                id: 'causas',
                rotulo: `Nas ${causas.length} maiores causas`,
                valor: dinheiroInteiro(resumo.causas.valor_em_risco),
                nota: `em risco, ${plural(resumo.causas.quantidade, 'pedido', 'pedidos')}`,
              },
              {
                id: 'resto',
                rotulo: 'Fora das causas',
                valor: dinheiroInteiro(resumo.resto.valor_em_risco),
                nota: `em risco, ${plural(resumo.resto.quantidade, 'pedido', 'pedidos')}`,
              },
              {
                id: 'maior',
                rotulo: 'Principal causa, segundo a IA',
                valor: maior.titulo,
                nota: `${dinheiroInteiro(maior.valor_em_risco)} em risco`,
              },
            ]}
          />

          <div className="cartao cartao-tabela">
            <Tabela
              nome="As maiores causas das exceções"
              itens={causas}
              chave={(c) => c.codigo}
              colunas={[
                {
                  id: 'causa',
                  titulo: 'Causa',
                  celula: (c) => (
                    <>
                      {c.titulo}
                      <small>{c.excecao}</small>
                    </>
                  ),
                },
                { id: 'parte', titulo: 'Parte dos casos do tipo', celula: (c) => <Parte causa={c} /> },
                {
                  id: 'risco',
                  titulo: 'Em risco',
                  numerica: true,
                  celula: (c) => <strong>{dinheiroInteiro(c.valor_em_risco)}</strong>,
                },
                { id: 'explicacao', titulo: 'Hipótese', longa: true, celula: (c) => c.explicacao },
                { id: 'acao', titulo: 'O que mudar', longa: true, celula: (c) => c.acao },
                {
                  id: 'responsavel',
                  titulo: 'Responsável',
                  celula: (c) => <span className="etiqueta etiqueta-valor etiqueta-quebra">{c.responsavel}</span>,
                },
              ]}
            />
          </div>

          <p className="nota">
            A ordem é a da IA, de quem ela vê como principal: o valor em risco, a perda se ninguém tratar
            <Termo id="valorEmRisco" />, é o dado ao lado, não o critério único. Tratar pedido a pedido não basta: enquanto a origem não mudar, novas
            exceções chegam.
          </p>
        </>
      )}

      {prazo.alarmes_falsos > 0 && <PrazoErrado prazo={prazo} />}

      {investigacao && (
        <p className="nota">
          O agente de IA escolheu o que cruzar ({plural(investigacao.consultas, 'cruzamento', 'cruzamentos')}) em{' '}
          {dataHora(investigacao.feito_em)} e apontou as maiores causas. O código contou os casos, somou o
          valor em risco e só aceitou o que se concentra. A hipótese e o que mudar são texto da IA. O que sobra
          são os pedidos sem uma causa que se concentre: tratam-se um a um, pela fila.
        </p>
      )}
    </div>
  )
}

function PrazoErrado({ prazo }: { prazo: Dados['prazo_errado'] }) {
  const parte = (100 * prazo.alarmes_falsos) / prazo.atrasos_abertos
  return (
    <section className="cartao bloco">
      <h3>Prazo calculado errado</h3>
      <p>
        <strong>
          {numero(prazo.alarmes_falsos)} dos {numero(prazo.atrasos_abertos)} atrasos abertos ({percentual(parte)}) não
          são atrasos.
        </strong>{' '}
        O sistema soma o prazo em dias corridos, mas a regra do negócio conta dias úteis. Pela data correta,{' '}
        {numero(prazo.entregues_no_prazo)} foram entregues no prazo e {numero(prazo.ainda_no_prazo)} ainda estão no
        prazo.
      </p>
      <p>
        A data registrada vem antes da correta em {numero(prazo.data_antes_da_correta)} dos {numero(prazo.pedidos)}{' '}
        pedidos.
      </p>
      <p>
        <strong>O que mudar:</strong> {prazo.acao}. <strong>Responsável:</strong> {prazo.responsavel}.
      </p>
      <p className="descricao">
        Quem achou este erro foi o código, não a IA. Os alarmes falsos são encerrados e não têm valor em risco, por
        isso ficam fora da soma das causas acima.
      </p>
    </section>
  )
}

function Parte({ causa }: { causa: Causa }) {
  return (
    <div className="parte-do-tipo">
      <span className="trilho" aria-hidden="true">
        <span style={{ width: `${causa.percentual}%` }} />
      </span>
      <span>
        <strong>{percentual(causa.percentual)}</strong> · {numero(causa.casos)} de {numero(causa.total)}
        <small>{percentual(causa.percentual_nos_outros)} nos outros problemas</small>
      </span>
    </div>
  )
}
