import type { ReactNode } from 'react'
import { data, dinheiro, plural, porcentagem } from '../formato.ts'
import type { DetalheCaso } from '../tipos.ts'

const ORIGEM_DA_CHANCE: Record<DetalheCaso['probabilidades']['cancelar_origem'], string> = {
  tabela_de_atraso: 'Pela faixa de dias de atraso.',
  entregue: 'O pedido já foi entregue, então não deve cancelar.',
  premissa: 'Chance padrão para este tipo de exceção.',
}

const diasUteis = (dias: number) => plural(dias, 'dia útil', 'dias úteis')

/** A coluna da esquerda do caso aberto: o caso, por que ficou com uma pessoa e o cliente. */
export default function CasoDados({ caso }: { caso: DetalheCaso }) {
  const { excecao, probabilidades: chance, risco } = caso
  return (
    <div className="caso-coluna">
      <section aria-labelledby="caso-titulo-caso">
        <h3 id="caso-titulo-caso">O caso</h3>
        <dl className="pares">
          <Par rotulo="Atraso">
            {excecao.dias_atraso === 0 ? 'Sem atraso' : diasUteis(excecao.dias_atraso)}
            {excecao.entregue && ', já entregue'}
            <small>Prometido para {data(excecao.data_prometida)}</small>
          </Par>
          <Par rotulo="Chance de cancelar">
            <strong>{porcentagem(chance.cancelar)}</strong> · {dinheiro(risco.cancelamento)} em risco
            <small>{ORIGEM_DA_CHANCE[chance.cancelar_origem]}</small>
          </Par>
          <Par rotulo="Chance de recomprar">
            <strong>{porcentagem(chance.recompra)}</strong>, e {porcentagem(chance.recompra_mal_resolvido)} se o caso
            for mal resolvido
            {chance.recompra_entra_no_risco ? (
              <> · {dinheiro(risco.recompra)} em risco</>
            ) : (
              <small>Este caso não entra na conta da recompra.</small>
            )}
          </Par>
          <Par rotulo="Valor em risco">
            <strong>{dinheiro(risco.total)}</strong>
            <small>Soma de cancelamento, reenvio, atendimento e recompra.</small>
          </Par>
          <Par rotulo="Produto">
            {excecao.produto}
            <small>
              {plural(excecao.qtd_itens, 'item', 'itens')} · {dinheiro(excecao.valor)}
            </small>
          </Par>
          <Par rotulo="Transportadora">
            {excecao.transportadora} · {excecao.uf}
          </Par>
        </dl>
      </section>
      <PorQueFicouComVoce caso={caso} />
      <OutrasExcecoes caso={caso} />
    </div>
  )
}

function Par({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  return (
    <div>
      <dt>{rotulo}</dt>
      <dd>{children}</dd>
    </div>
  )
}

function PorQueFicouComVoce({ caso }: { caso: DetalheCaso }) {
  const { por_que_pessoa: p, cliente } = caso
  // Reembolso tem limite próprio, e o caso que aguarda o agente ainda não passou pelas travas.
  const semExplicacao = p.regra === 'aguardando_ia' || p.regra === 'reembolso_acima_do_limite'
  const acimaDoLimite = !semExplicacao && p.custo_acao > p.limite_por_acao
  const explicacoes: string[] = []
  if (acimaDoLimite) {
    explicacoes.push(
      `A ação custa ${dinheiro(p.custo_acao)}; a trava deixa sair sem aprovação até ${dinheiro(p.limite_por_acao)} por ação.`,
    )
  }
  if (p.regra === 'cliente_com_varias_excecoes') {
    const abertas = plural(cliente.excecoes_abertas, 'exceção aberta', 'exceções abertas')
    explicacoes.push(
      `Este cliente tem ${abertas}. A partir de ${p.excecoes_por_cliente}, as travas não deixam nada sair sozinho para ele` +
        (acimaDoLimite
          ? '.'
          : `, mesmo com a ação abaixo do limite: ela custa ${dinheiro(p.custo_acao)} e o limite é ${dinheiro(p.limite_por_acao)}.`),
    )
  }
  return (
    <section className="caso-motivo" aria-labelledby="caso-titulo-motivo">
      <h3 id="caso-titulo-motivo">Por que ficou com você</h3>
      <p>{p.motivo}</p>
      {explicacoes.map((texto) => (
        <p key={texto}>{texto}</p>
      ))}
    </section>
  )
}

function OutrasExcecoes({ caso }: { caso: DetalheCaso }) {
  const { cliente, outras_excecoes: outras } = caso
  return (
    <section aria-labelledby="caso-titulo-outras">
      <h3 id="caso-titulo-outras">Outras exceções do cliente {cliente.customer_id}</h3>
      <p className="descricao">
        {plural(cliente.n_pedidos, 'pedido', 'pedidos')} · {dinheiro(cliente.receita_acumulada)} em compras
        {cliente.alto_valor && ' · cliente de alto valor'}
      </p>
      {outras.length === 0 ? (
        <p className="descricao">Este cliente não tem outra exceção aberta.</p>
      ) : (
        <ul className="outras">
          {outras.map((o) => (
            <li key={o.order_id}>
              <div className="outra-topo">
                <strong>{o.order_id}</strong>
                <span>{o.tipo_rotulo}</span>
                {o.na_lista_de_hoje && <span className="etiqueta etiqueta-neutra">Também na sua lista</span>}
              </div>
              <small>
                {o.dias_atraso === 0 ? 'Sem atraso' : `${diasUteis(o.dias_atraso)} de atraso`} · {dinheiro(o.valor)}
              </small>
              <small>Ação: {o.acao_rotulo}</small>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
