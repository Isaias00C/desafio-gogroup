import { useEffect, useRef } from 'react'
import { useApi } from '../api.ts'
import { data, dinheiro, numero, plural } from '../formato.ts'
import { useInvestigacao } from '../investigacao.ts'
import type { DetalheExcecao, GrupoFiltro, Opcao } from '../tipos.ts'
import { mudarUrl } from '../url.ts'
import AgenteIA from './AgenteIA.tsx'
import Aprovacao from './Aprovacao.tsx'
import Barras from './Barras.tsx'
import Consultado from './Consultado.tsx'
import Etiquetas from './Etiquetas.tsx'
import Link from './Link.tsx'
import { EM_RISCO } from './series.ts'

type Rotulo = (grupo: GrupoFiltro, codigo: string) => string

export default function DetalhePedido({ pedido, rotulo }: { pedido: string; rotulo: Rotulo }) {
  const janela = useRef<HTMLDialogElement>(null)
  const consulta = useApi<DetalheExcecao>(`/api/excecoes/${encodeURIComponent(pedido)}`)

  useEffect(() => {
    if (!janela.current?.open) janela.current?.showModal()
  }, [])

  return (
    <dialog
      ref={janela}
      className="detalhe"
      aria-labelledby="titulo-pedido"
      onClose={() => mudarUrl({ pedido: null })}
      onClick={(e) => e.target === e.currentTarget && e.currentTarget.close()}
    >
      <div className="detalhe-corpo">
        <div className="detalhe-topo">
          <h2 id="titulo-pedido">Pedido {pedido}</h2>
          <button type="button" className="botao" onClick={() => janela.current?.close()}>
            Fechar
          </button>
        </div>
        <Consultado consulta={consulta}>{(d) => <Conteudo d={d} rotulo={rotulo} />}</Consultado>
      </div>
    </dialog>
  )
}

function Conteudo({ d, rotulo }: { d: DetalheExcecao; rotulo: Rotulo }) {
  const { resultado, inicio, erro, iniciar } = useInvestigacao(d.order_id)
  const investigacao = resultado ?? d.investigacao
  // Depois de investigado, vale a decisão da IA, com o custo e o valor dela.
  const atual = investigacao
    ? { ...investigacao, motivo: investigacao.justificativa }
    : { ...d, custo: d.custo_acao }

  return (
    <>
      <p className="descricao">
        {d.produto}, {d.marca}
      </p>

      {d.alerta && (
        <p className="alerta">
          <strong>Antes de agir:</strong> {d.alerta}
        </p>
      )}

      <section className="detalhe-decisao">
        <h3>{rotulo('decisao', atual.decisao)}</h3>
        <p className="texto-ia">{atual.motivo}</p>
        <Etiquetas
          order_id={d.order_id}
          decisao={atual.decisao}
          origem={atual.origem}
          requer_aprovacao={atual.requer_aprovacao}
        />
        <Aprovacao pedido={d.order_id} decisao={atual.decisao} requerAprovacao={atual.requer_aprovacao} />
      </section>

      <AgenteIA
        inicio={inicio}
        erro={erro}
        investigacao={investigacao}
        opcoes={d.opcoes}
        rotuloDecisao={(codigo) => rotulo('decisao', codigo)}
        iniciar={iniciar}
      />

      <dl className="detalhe-numeros">
        <div>
          <dt>Em risco</dt>
          <dd>{dinheiro(d.valor_em_risco)}</dd>
          <dd className="numero-nota">Perda esperada sem tratar</dd>
        </div>
        <div>
          <dt>Custo da ação</dt>
          <dd>{dinheiro(atual.custo)}</dd>
          <dd className="numero-nota">Pago mesmo se não funcionar</dd>
        </div>
        <div>
          <dt>Recuperável</dt>
          <dd>{dinheiro(atual.valor_recuperavel)}</dd>
          <dd className="numero-nota">
            {atual.valor_recuperavel < 0 ? 'A ação custa mais do que evita' : 'Estimativa, já sem o custo'}
          </dd>
        </div>
      </dl>

      {d.opcoes.length > 0 && <Opcoes opcoes={d.opcoes} atual={atual.decisao} />}

      <section>
        <h3>De onde vem o risco</h3>
        <Barras
          series={[EM_RISCO]}
          formatar={dinheiro}
          linhas={d.composicao_risco.map((c) => ({ id: c.codigo, rotulo: c.rotulo, valores: [c.valor] }))}
        />
      </section>

      <section>
        <h3>Exceção</h3>
        <dl className="ficha">
          <Campo rotulo="Tipo" valor={rotulo('tipo', d.tipo)} />
          <Campo rotulo="Situação" valor={rotulo('status', d.status)} />
          <Campo
            rotulo="Lugar na fila"
            valor={
              d.posicao === null
                ? 'Fora da fila, encerrar em lote'
                : `${numero(d.posicao)}º, ${d.tratar_hoje ? 'tratar hoje' : 'fora da lista de hoje'}`
            }
          />
          <div>
            <dt>Causa provável</dt>
            <dd>
              {d.causa_provavel ? (
                <Link href="?aba=causas">{d.causa_provavel.titulo}</Link>
              ) : (
                'Sem causa de processo identificada'
              )}
            </dd>
          </div>
        </dl>
      </section>

      <section>
        <h3>Datas</h3>
        <dl className="ficha">
          <Campo rotulo="Pedido feito" valor={data(d.data_pedido)} />
          <Campo rotulo="Exceção aberta" valor={data(d.data_abertura)} />
          <Campo rotulo="Prometida pelo sistema" valor={data(d.data_prometida_sistema)} />
          <Campo rotulo="Prometida correta" valor={data(d.data_prometida_correta)} />
          <Campo rotulo="Entrega" valor={d.data_entrega ? data(d.data_entrega) : 'Ainda não entregue'} />
          <Campo
            rotulo="Atraso"
            valor={d.dias_atraso > 0 ? plural(d.dias_atraso, 'dia útil', 'dias úteis') : 'Sem atraso'}
          />
        </dl>
        {d.data_prometida_sistema !== d.data_prometida_correta && (
          <p className="descricao">
            O sistema contou o prazo em dias corridos. A data correta conta só os dias úteis.
          </p>
        )}
        {d.alarme_falso && (
          <p>
            <strong>Alarme falso:</strong> aberto como atraso, mas no prazo pela data correta.
          </p>
        )}
      </section>

      <section>
        <h3>Pedido e entrega</h3>
        <dl className="ficha">
          <Campo rotulo="Valor pago" valor={dinheiro(d.valor)} />
          <Campo rotulo="Itens" valor={`${numero(d.qtd_itens)}${d.brinde ? ', com brinde' : ''}`} />
          <Campo rotulo="Transportadora" valor={d.transportadora} />
          <Campo rotulo="Destino" valor={`${d.cidade}/${d.uf}`} />
        </dl>
      </section>

      <section>
        <h3>Produção</h3>
        <dl className="ficha">
          <Campo rotulo="Centro de distribuição" valor={d.cd} />
          <Campo rotulo="Turno" valor={d.turno} />
          <Campo rotulo="Impressora" valor={d.maquina} />
          <Campo rotulo="Lote" valor={d.lote} />
        </dl>
      </section>

      <section>
        <h3>Cliente</h3>
        <dl className="ficha">
          <Campo rotulo="Pedidos já feitos" valor={numero(d.cliente.n_pedidos)} />
          <Campo rotulo="Receita acumulada" valor={dinheiro(d.cliente.receita_acumulada)} />
          <Campo rotulo="Cliente de alto valor" valor={d.cliente.alto_valor ? 'Sim' : 'Não'} />
        </dl>
      </section>
    </>
  )
}

function Opcoes({ opcoes, atual }: { opcoes: Opcao[]; atual: string }) {
  return (
    <section>
      <h3>Opções para este pedido</h3>
      <table className="opcoes">
        <thead>
          <tr>
            <th scope="col">Ação</th>
            <th scope="col">Custo</th>
            <th scope="col">Recuperável</th>
          </tr>
        </thead>
        <tbody>
          {opcoes.map((o) => (
            <tr key={o.codigo} aria-current={o.codigo === atual || undefined}>
              <th scope="row">
                {o.rotulo}
                {o.codigo === atual && <small>Decisão atual</small>}
                {o.requer_aprovacao && <small>Precisa de aprovação</small>}
              </th>
              <td>{dinheiro(o.custo)}</td>
              <td>{dinheiro(o.valor_recuperavel)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}

function Campo({ rotulo, valor }: { rotulo: string; valor: string | null }) {
  return (
    <div>
      <dt>{rotulo}</dt>
      <dd>{valor || 'Não informado'}</dd>
    </div>
  )
}
