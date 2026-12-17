import { data, dinheiro, numero, plural } from '../formato.ts'
import type { Excecao, GrupoFiltro } from '../tipos.ts'
import { mudarUrl } from '../url.ts'
import Etiquetas from './Etiquetas.tsx'
import { ordenarPor, type CampoOrdem, type Direcao } from './filtros.ts'

type Props = {
  itens: Excecao[]
  campo: CampoOrdem
  direcao: Direcao
  rotulo: (grupo: GrupoFiltro, codigo: string) => string
}

export default function TabelaExcecoes({ itens, campo, direcao, rotulo }: Props) {
  function cabecalho(id: CampoOrdem, texto: string, classe?: string) {
    const ativo = campo === id
    const crescente = direcao === 'asc'
    return (
      <th
        scope="col"
        className={classe}
        aria-sort={ativo ? (crescente ? 'ascending' : 'descending') : undefined}
      >
        <button type="button" onClick={() => ordenarPor(id, ativo ? (crescente ? 'desc' : 'asc') : undefined)}>
          {texto}
          <span aria-hidden="true" className="seta">
            {ativo ? (crescente ? '▲' : '▼') : '↕'}
          </span>
        </button>
      </th>
    )
  }

  return (
    <table className="excecoes">
      <thead>
        <tr>
          {cabecalho('posicao', 'Fila')}
          <th scope="col">Pedido</th>
          <th scope="col">Exceção</th>
          <th scope="col">Decisão e motivo</th>
          {cabecalho('valor_recuperavel', 'Recuperável', 'direita')}
          {cabecalho('valor_em_risco', 'Em risco', 'direita')}
          {cabecalho('valor', 'Valor pago', 'direita')}
          {cabecalho('dias_atraso', 'Atraso', 'direita')}
          {cabecalho('data_abertura', 'Aberta em', 'direita')}
        </tr>
      </thead>
      <tbody>
        {itens.map((item) => {
          const abrir = () => mudarUrl({ pedido: item.order_id })
          return (
            <tr key={item.order_id} onClick={abrir}>
              <td className="col-fila">
                {item.posicao === null ? <small>Em lote</small> : <strong>{numero(item.posicao)}º</strong>}
                {item.tratar_hoje && <span className="etiqueta etiqueta-hoje">Hoje</span>}
              </td>
              <td className="col-pedido">
                <button
                  type="button"
                  className="botao-texto"
                  aria-haspopup="dialog"
                  onClick={(e) => {
                    e.stopPropagation()
                    abrir()
                  }}
                >
                  {item.order_id}
                </button>
                <small>{item.produto}</small>
                <small>{item.marca}</small>
              </td>
              <td className="col-excecao">
                {rotulo('tipo', item.tipo)}
                <small>{rotulo('status', item.status)}</small>
                <small>
                  {item.transportadora && `${item.transportadora}, `}
                  {item.cidade}/{item.uf}
                </small>
                {item.causa_provavel && <small>Causa provável: {item.causa_provavel.titulo}</small>}
                {item.alarme_falso && <span className="etiqueta">Alarme falso</span>}
              </td>
              <td className="col-decisao">
                <strong>{rotulo('decisao', item.decisao)}</strong>
                <small>{item.motivo}</small>
                <Etiquetas
                  order_id={item.order_id}
                  decisao={item.decisao}
                  origem={item.origem}
                  requer_aprovacao={item.requer_aprovacao}
                  envio_automatico={item.envio_automatico}
                  para_pessoa_motivo={item.para_pessoa_motivo}
                />
              </td>
              <td className="direita" data-rotulo="Recuperável">
                <strong>{dinheiro(item.valor_recuperavel)}</strong>
              </td>
              <td className="direita" data-rotulo="Em risco">
                {dinheiro(item.valor_em_risco)}
              </td>
              <td className="direita" data-rotulo="Valor pago">
                {dinheiro(item.valor)}
              </td>
              <td className="direita" data-rotulo="Atraso">
                {item.dias_atraso > 0 ? plural(item.dias_atraso, 'dia útil', 'dias úteis') : 'Sem atraso'}
              </td>
              <td className="direita" data-rotulo="Aberta em">
                {data(item.data_abertura)}
              </td>
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}
