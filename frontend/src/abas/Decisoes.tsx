import { useApi } from '../api.ts'
import Barras from '../componentes/Barras.tsx'
import Cartao from '../componentes/Cartao.tsx'
import Consultado from '../componentes/Consultado.tsx'
import Divisao from '../componentes/Divisao.tsx'
import { EM_RISCO, QUANTIDADE, RECUPERAVEL } from '../componentes/series.ts'
import { dinheiroInteiro, numero, percentual } from '../formato.ts'
import type { Decisoes as Dados } from '../tipos.ts'

export default function Decisoes() {
  const consulta = useApi<Dados>('/api/decisoes')
  return (
    <Consultado consulta={consulta} altura="40rem" vazio={(d) => d.por_decisao.length === 0}>
      {(dados) => <Conteudo dados={dados} />}
    </Consultado>
  )
}

function Conteudo({ dados }: { dados: Dados }) {
  const { origem, aprovacao } = dados
  const decisoes = dados.por_decisao.toSorted((a, b) => b.quantidade - a.quantidade)
  const total = decisoes.reduce((soma, d) => soma + d.quantidade, 0)

  return (
    <div className="grade-cartoes">
      <Cartao titulo="Quem decidiu" descricao={textoOrigem(origem)}>
        <Divisao
          partes={[
            { rotulo: 'Regra', quantidade: origem.regra, cor: 'var(--neutra)', nota: 'Cálculo fixo no código' },
            { rotulo: 'IA', quantidade: origem.ia, cor: 'var(--ia)', nota: 'Agente de IA' },
          ]}
        />
      </Cartao>

      <Cartao titulo="Quem precisa aprovar" descricao="Algumas decisões só seguem com o aval de uma pessoa.">
        <Divisao
          partes={[
            {
              rotulo: 'Automáticas',
              quantidade: aprovacao.automatica,
              cor: 'var(--neutra)',
              nota: 'Podem seguir sem aprovação',
            },
            {
              rotulo: 'Precisam de aprovação',
              quantidade: aprovacao.requer_aprovacao,
              cor: 'var(--atencao)',
              nota: 'Esperam uma pessoa confirmar',
            },
          ]}
        />
      </Cartao>

      <Cartao titulo="Pedidos por decisão" descricao="Escolha uma decisão para ver os pedidos dela.">
        <Barras
          series={[QUANTIDADE]}
          formatar={numero}
          linhas={decisoes.map((d) => ({
            id: d.codigo,
            rotulo: d.rotulo,
            nota: d.requer_aprovacao && 'Precisa de aprovação',
            link: `?aba=excecoes&ver=todos&decisao=${encodeURIComponent(d.codigo)}`,
            valores: [d.quantidade],
            extra: [{ rotulo: 'do total', valor: percentual(total ? (d.quantidade / total) * 100 : 0) }],
          }))}
        />
      </Cartao>

      <Cartao
        titulo="Valor por decisão"
        descricao="Em risco é a perda esperada se ninguém tratar. Recuperável é a parte que a decisão evita, já sem o custo dela. Fica negativo quando a ação custa mais do que evita."
      >
        <Barras
          series={[EM_RISCO, RECUPERAVEL]}
          formatar={dinheiroInteiro}
          linhas={decisoes.map((d) => ({
            id: d.codigo,
            rotulo: d.rotulo,
            valores: [d.valor_em_risco, d.valor_recuperavel],
          }))}
        />
      </Cartao>

      <Cartao
        inteiro
        titulo="Decisões por tipo de exceção"
        descricao="Quantidade de pedidos. Quanto mais forte a cor, mais pedidos."
      >
        <Matriz porTipo={dados.por_tipo} decisoes={decisoes.filter((d) => d.quantidade > 0)} />
      </Cartao>
    </div>
  )
}

function textoOrigem({ regra, ia }: Dados['origem']) {
  if (ia === 0) return 'Por enquanto, todas as decisões vêm de regras escritas no código. Nenhuma foi tomada por IA.'
  if (regra === 0) return 'Todas as decisões foram tomadas pelo agente de IA.'
  return 'Parte das decisões vem de regras escritas no código e parte do agente de IA.'
}

type MatrizProps = { porTipo: Dados['por_tipo']; decisoes: Dados['por_decisao'] }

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
              const forca = 10 + (n / maior) * 50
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
