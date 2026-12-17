import { useApi } from '../api.ts'
import { data, diferenca, dinheiroInteiro, numero, numeroDecimal } from '../formato.ts'
import type { Resumo } from '../tipos.ts'
import Barras from './Barras.tsx'
import Consultado from './Consultado.tsx'
import Link from './Link.tsx'
import { FILAS } from './series.ts'

export default function ResumoGeral() {
  const consulta = useApi<Resumo>('/api/resumo')
  return (
    <>
      <div className="topo-titulo">
        <h1>Exceções de pedidos</h1>
        {consulta.dados && <p>Situação em {data(consulta.dados.data_referencia)}</p>}
      </div>
      <Consultado consulta={consulta} altura="17rem">
        {(resumo) => <Conteudo resumo={resumo} />}
      </Consultado>
    </>
  )
}

function Conteudo({ resumo }: { resumo: Resumo }) {
  const { hoje, faixa_hoje: faixa } = resumo
  const [nossa, chegada] = FILAS
  const numeros = [
    {
      rotulo: 'Custo das ações de hoje',
      valor: dinheiroInteiro(hoje.custo_acoes),
      nota: 'Já descontado do valor recuperável',
    },
    {
      rotulo: 'Precisam de aprovação hoje',
      valor: numero(hoje.requer_aprovacao),
      nota: `Dos ${numero(hoje.pedidos)} pedidos de hoje`,
    },
    {
      rotulo: 'Pedidos com exceção',
      valor: numero(resumo.total_excecoes),
      nota: `${numeroDecimal(resumo.dias_de_fila)} dias de fila, a ${numero(resumo.capacidade_dia)} por dia`,
    },
    {
      rotulo: 'Em risco na fila toda',
      valor: dinheiroInteiro(resumo.valor_em_risco),
      nota: `Perda esperada se ninguém tratar, de ${dinheiroInteiro(resumo.valor_pago_total)} pagos`,
    },
    {
      rotulo: 'Recuperável na fila toda',
      valor: dinheiroInteiro(resumo.valor_recuperavel),
      nota: 'Estimativa, já sem o custo das ações',
    },
    {
      rotulo: 'Alarmes falsos',
      valor: numero(resumo.alarmes_falsos),
      nota: `No prazo. Encerrados em lote, fora dos ${numero(hoje.pedidos)}`,
    },
  ]

  return (
    <div className="resumo">
      <section className="destaque" aria-labelledby="titulo-hoje">
        <h2 id="titulo-hoje">
          Estimativa do que se recupera tratando {numero(hoje.pedidos)} pedidos hoje
        </h2>
        <p className="destaque-valor">{dinheiroInteiro(hoje.recuperavel_nossa_fila)}</p>
        <p className="descricao">
          De {dinheiroInteiro(faixa.minimo)} a {dinheiroInteiro(faixa.maximo)}, conforme as premissas.{' '}
          <Link href="?aba=impacto#premissas">Ver premissas</Link>
        </p>
        {hoje.recuperavel_nossa_fila < 0 && <p>As ações custam mais do que evitam perder.</p>}
        <Barras
          series={[{ ...nossa, rotulo: 'recuperáveis hoje' }]}
          formatar={dinheiroInteiro}
          linhas={[
            { id: 'nossa', rotulo: nossa.rotulo, valores: [hoje.recuperavel_nossa_fila] },
            {
              id: 'chegada',
              rotulo: chegada.rotulo,
              valores: [hoje.recuperavel_ordem_chegada],
              cor: chegada.cor,
            },
          ]}
        />
        <p>
          <strong>{diferenca(hoje.ganho)}</strong> do que por ordem de chegada.
        </p>
      </section>
      <dl className="numeros">
        {numeros.map((n) => (
          <div key={n.rotulo}>
            <dt>{n.rotulo}</dt>
            <dd className="numero-valor">{n.valor}</dd>
            <dd className="numero-nota">{n.nota}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}
