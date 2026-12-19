import { useApi } from '../api.ts'
import Consultado from '../componentes/Consultado.tsx'
import FaixaNumeros from '../componentes/FaixaNumeros.tsx'
import Pilulas from '../componentes/Pilulas.tsx'
import Tabela from '../componentes/Tabela.tsx'
import Termo from '../componentes/Termo.tsx'
import { dinheiroInteiro, numero } from '../formato.ts'
import type { Decisoes as Dados } from '../tipos.ts'
import { mudarUrl, useParametros } from '../url.ts'

export default function Decisoes() {
  const consulta = useApi<Dados>('/api/decisoes')
  return (
    <div className="tela">
      <h2 className="titulo-dia">Decisões</h2>
      <Consultado consulta={consulta} altura="40rem" vazio={(d) => d.por_decisao.length === 0}>
        {(dados) => <Conteudo dados={dados} />}
      </Consultado>
    </div>
  )
}

type Decisao = Dados['por_decisao'][number]

/** O filtro fica em `aprovacao` na URL. */
const FILTROS = [
  { id: null, rotulo: 'Todas', serve: () => true },
  { id: 'nao', rotulo: 'Nunca pedem aprovação', serve: (d: Decisao) => !d.requer_aprovacao },
  { id: 'sim', rotulo: 'Podem pedir aprovação', serve: (d: Decisao) => d.requer_aprovacao },
]

function Conteudo({ dados }: { dados: Dados }) {
  const { origem, aprovacao } = dados
  const decisoes = dados.por_decisao.toSorted((a, b) => b.quantidade - a.quantidade)
  const parametros = useParametros()
  const filtro = FILTROS.find((f) => f.id === parametros.get('aprovacao')) ?? FILTROS[0]
  const mostradas = decisoes.filter(filtro.serve)
  const maior = Math.max(1, ...decisoes.map((d) => d.quantidade))
  const soma = (campo: 'quantidade' | 'sem_aprovacao' | 'valor_em_risco' | 'valor_recuperavel') =>
    mostradas.reduce((total, d) => total + d[campo], 0)

  return (
    <div className="pilha">
      <FaixaNumeros
        itens={[
          { id: 'total', rotulo: 'Decisões', valor: numero(origem.regra + origem.ia) },
          { id: 'regra', rotulo: 'Por regra', valor: numero(origem.regra) },
          {
            id: 'ia',
            rotulo: (
              <>
                Por IA
                <Termo id="regraOuIa" />
              </>
            ),
            valor: numero(origem.ia),
            classe: 'texto-ia',
          },
          { id: 'sem', rotulo: 'Não precisam de aprovação', valor: numero(aprovacao.automatica) },
          {
            id: 'com',
            rotulo: (
              <>
                Precisam de aprovação
                <Termo id="precisaAprovacao" />
              </>
            ),
            valor: numero(aprovacao.requer_aprovacao),
            classe: 'texto-atencao',
          },
          {
            id: 'liberadas',
            rotulo: (
              <>
                Liberadas pela regra
                <Termo id="liberado" />
              </>
            ),
            valor: numero(aprovacao.liberada_pela_regra),
            classe: 'texto-feito',
          },
        ]}
      />

      <Pilulas
        nome="Quais decisões mostrar"
        opcoes={FILTROS.map((f) => ({ id: f.id, rotulo: f.rotulo, total: decisoes.filter(f.serve).length }))}
        ativa={filtro.id}
        escolher={(id) => mudarUrl({ aprovacao: id })}
      />

      {mostradas.length === 0 ? (
        <p className="aviso">Nenhuma decisão deste tipo.</p>
      ) : (
        <div className="cartao cartao-tabela">
          <Tabela
            nome="Pedidos e valor por decisão"
            itens={mostradas}
            chave={(d) => d.codigo}
            colunas={[
              { id: 'decisao', titulo: 'Decisão', celula: (d) => d.rotulo },
              {
                id: 'aprovacao',
                titulo: 'Aprovação',
                celula: (d) =>
                  d.requer_aprovacao ? (
                    <span className="etiqueta etiqueta-atencao etiqueta-quebra">
                      {d.sem_aprovacao > 0 ? 'Aprovar o que não for liberado' : 'Precisa aprovar'}
                    </span>
                  ) : (
                    <span className="etiqueta etiqueta-neutra">Não precisa</span>
                  ),
              },
              {
                id: 'pedidos',
                titulo: 'Pedidos',
                numerica: true,
                total: numero(soma('quantidade')),
                celula: (d) => (
                  <span className="com-barra">
                    <span className="trilho" aria-hidden="true">
                      <span style={{ width: `${(d.quantidade / maior) * 100}%` }} />
                    </span>
                    <span>{numero(d.quantidade)}</span>
                  </span>
                ),
              },
              {
                id: 'liberados',
                titulo: 'Liberados',
                numerica: true,
                total: numero(soma('sem_aprovacao')),
                celula: (d) => numero(d.sem_aprovacao),
              },
              {
                id: 'risco',
                titulo: 'Em risco',
                numerica: true,
                total: dinheiroInteiro(soma('valor_em_risco')),
                celula: (d) => dinheiroInteiro(d.valor_em_risco),
              },
              {
                id: 'recuperavel',
                titulo: 'Recuperável',
                numerica: true,
                total: dinheiroInteiro(soma('valor_recuperavel')),
                celula: (d) => dinheiroInteiro(d.valor_recuperavel),
              },
            ]}
          />
        </div>
      )}

      <p className="nota">
        Em risco
        <Termo id="valorEmRisco" />: perda se ninguém tratar. Recuperável
        <Termo id="valorRecuperavel" />: a parte que a ação evita, já sem o custo dela
        <Termo id="custoAcao" />. Fica negativo quando a ação custa mais do que evita.
        {origem.ia > 0 &&
          ' Onde a IA decidiu, vale o valor da decisão dela, e o total pode diferir do das outras telas.'}
      </p>

      <details className="cartao dobra">
        <summary>Ver por tipo de exceção</summary>
        <div className="dobra-corpo area-matriz">
          <p className="descricao">Quantidade de pedidos. Quanto mais forte a cor, mais pedidos.</p>
          <Matriz porTipo={dados.por_tipo} decisoes={decisoes.filter((d) => d.quantidade > 0)} />
        </div>
      </details>
    </div>
  )
}

type MatrizProps = { porTipo: Dados['por_tipo']; decisoes: Decisao[] }

function Matriz({ porTipo, decisoes }: MatrizProps) {
  const linhas = porTipo
    .map((tipo) => ({
      ...tipo,
      total: tipo.decisoes.reduce((soma, d) => soma + d.quantidade, 0),
      porCodigo: new Map(tipo.decisoes.map((d) => [d.codigo, d.quantidade])),
    }))
    .toSorted((a, b) => b.total - a.total)
  const maior = Math.max(1, ...linhas.flatMap((l) => [...l.porCodigo.values()]))

  return (
    <table className="matriz">
      <thead>
        <tr>
          <th scope="col">Exceção</th>
          {decisoes.map((d) => (
            <th scope="col" key={d.codigo}>
              {d.rotulo}
            </th>
          ))}
          <th scope="col">Total</th>
        </tr>
      </thead>
      <tbody>
        {linhas.map((linha) => (
          <tr key={linha.tipo}>
            <th scope="row">{linha.rotulo}</th>
            {decisoes.map((d) => {
              const n = linha.porCodigo.get(d.codigo) ?? 0
              // Parte de 10% para o menor valor ainda se destacar do zero.
              const forca = 10 + (n / maior) * 40
              return n === 0 ? (
                <td key={d.codigo} className="matriz-zero">
                  0
                </td>
              ) : (
                <td
                  key={d.codigo}
                  data-rotulo={d.rotulo}
                  style={{ background: `color-mix(in srgb, var(--quantidade) ${forca}%, transparent)` }}
                >
                  {numero(n)}
                </td>
              )
            })}
            <td data-rotulo="Total" className="matriz-total">
              {numero(linha.total)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
