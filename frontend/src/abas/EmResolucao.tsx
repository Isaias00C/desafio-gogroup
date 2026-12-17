import { useRef } from 'react'
import { useApi } from '../api.ts'
import Consultado from '../componentes/Consultado.tsx'
import { DESTINATARIOS } from '../componentes/destinatarios.ts'
import DetalheResolucao from '../componentes/DetalheResolucao.tsx'
import { FAIXAS } from '../componentes/faixas.ts'
import Filtro from '../componentes/Filtro.tsx'
import MarcadorAtraso, { LegendaAtraso } from '../componentes/MarcadorAtraso.tsx'
import Paginacao from '../componentes/Paginacao.tsx'
import { useRotulo, type Rotulo } from '../componentes/rotulo.ts'
import { legivel, numero, plural } from '../formato.ts'
import type { Envio, Envios, SituacaoEnvio } from '../tipos.ts'
import { mudarUrl, useParametros } from '../url.ts'

// Nada nesta seção mostra valores em reais, mesmo que a API os mande.

const POR_PAGINA = 25

type Situacao = { id: SituacaoEnvio; rotulo: string; vazio: string; total: 'enviados' | 'para_pessoa' }

const SITUACOES: Situacao[] = [
  {
    id: 'enviado',
    rotulo: 'Mensagem enviada (simulada)',
    vazio: 'Nenhuma mensagem foi enviada.',
    total: 'enviados',
  },
  {
    id: 'pessoa',
    rotulo: 'Precisa de uma pessoa',
    vazio: 'Nenhum pedido precisa de uma pessoa.',
    total: 'para_pessoa',
  },
]

const limpar = () => mudarUrl({ pagina_resolucao: null, faixa: null, acao: null })

export default function EmResolucao() {
  const parametros = useParametros()
  const inicio = useRef<HTMLDivElement>(null)
  const { rotulo } = useRotulo()
  const situacao = SITUACOES.find((s) => s.id === parametros.get('situacao')) ?? SITUACOES[0]
  const pagina = Math.max(1, Number.parseInt(parametros.get('pagina_resolucao') ?? '', 10) || 1)
  const faixa = FAIXAS.find((f) => f.codigo === parametros.get('faixa'))?.codigo ?? ''
  const acao = parametros.get('acao') ?? ''

  const busca = new URLSearchParams({
    situacao: situacao.id,
    pagina: String(pagina),
    por_pagina: String(POR_PAGINA),
  })
  if (faixa) busca.set('faixa', faixa)
  if (acao) busca.set('acao', acao)
  const consulta = useApi<Envios>(`/api/envios?${busca}`)
  const aberto = parametros.get('pedido')

  const grupos = [
    { id: 'faixa', rotulo: 'Faixa de atraso', todos: 'Todas', valor: faixa, opcoes: consulta.dados?.por_faixa },
    { id: 'acao', rotulo: 'Ação', todos: 'Todas', valor: acao, opcoes: consulta.dados?.por_acao },
  ]
  const nomeDe = (grupo: (typeof grupos)[number]) =>
    grupo.opcoes?.find((o) => o.codigo === grupo.valor)?.rotulo ?? legivel(grupo.valor)
  const ativos = grupos
    .filter((g) => g.valor)
    .map((g) => ({
      id: g.id,
      rotulo: `${g.rotulo}: ${nomeDe(g)}`,
      remover: () => mudarUrl({ pagina_resolucao: null, [g.id]: null }),
    }))

  function irPara(nova: number) {
    mudarUrl({ pagina_resolucao: nova === 1 ? null : String(nova) })
    inicio.current?.scrollIntoView({ block: 'start' })
  }

  return (
    <>
      <div ref={inicio} />
      <h2>Em resolução</h2>
      <p className="descricao introducao">
        Pedidos que não dependem de aprovação de dinheiro. Uma regra do código dispara a mensagem, com texto
        pronto, e o pedido aguarda resposta. O envio é <strong>simulado</strong>: nenhum e-mail sai.
      </p>

      <div className="escolha">
        <fieldset>
          <legend className="so-leitor">Quais pedidos mostrar</legend>
          {SITUACOES.map((s) => (
            <label key={s.id}>
              <input
                type="radio"
                name="situacao"
                checked={s === situacao}
                // Cada situação tem as suas ações e faixas: os filtros não passam de uma para a outra.
                onChange={() =>
                  mudarUrl({
                    situacao: s === SITUACOES[0] ? null : s.id,
                    faixa: null,
                    acao: null,
                    pagina_resolucao: null,
                  })
                }
              />
              {s.rotulo}
              {consulta.dados && ` (${numero(consulta.dados[s.total])})`}
            </label>
          ))}
        </fieldset>
      </div>

      <Filtro ativos={ativos} podeLimpar={ativos.length > 0} limpar={limpar}>
        {grupos.map((g) => (
          <label key={g.id}>
            {g.rotulo}
            <select
              value={g.valor}
              disabled={!consulta.dados}
              data-usado={g.valor !== ''}
              onChange={(e) => mudarUrl({ pagina_resolucao: null, [g.id]: e.target.value })}
            >
              <option value="">{g.todos}</option>
              {g.valor && !g.opcoes?.some((o) => o.codigo === g.valor) && (
                <option value={g.valor}>{nomeDe(g)}</option>
              )}
              {g.opcoes?.map((o) => (
                <option key={o.codigo} value={o.codigo}>
                  {o.rotulo} ({numero(o.quantidade)})
                </option>
              ))}
            </select>
          </label>
        ))}
      </Filtro>
      <LegendaAtraso />

      <Consultado consulta={consulta} altura="30rem">
        {(dados) =>
          dados.itens.length > 0 ? (
            <>
              <p className="contagem" role="status">
                <strong>{plural(dados.total, 'pedido', 'pedidos')}</strong>, do maior atraso para o menor.
                Mostrando de {numero((dados.pagina - 1) * dados.por_pagina + 1)} a{' '}
                {numero((dados.pagina - 1) * dados.por_pagina + dados.itens.length)}
              </p>
              <ul className="envios">
                {dados.itens.map((item) => (
                  <Item key={item.order_id} item={item} rotulo={rotulo} />
                ))}
              </ul>
              <Paginacao pagina={pagina} paginas={Math.ceil(dados.total / POR_PAGINA)} irPara={irPara} />
            </>
          ) : (
            <div className="aviso">
              {dados.total > 0 ? (
                <>
                  <p>Esta página da lista não existe.</p>
                  <button type="button" className="botao" onClick={() => irPara(1)}>
                    Ir para a primeira
                  </button>
                </>
              ) : ativos.length > 0 ? (
                <>
                  <p>Nenhum pedido com esses filtros.</p>
                  <button type="button" className="botao" onClick={limpar}>
                    Limpar filtros
                  </button>
                </>
              ) : (
                <p>{situacao.vazio}</p>
              )}
            </div>
          )
        }
      </Consultado>
      {aberto && <DetalheResolucao key={aberto} pedido={aberto} rotulo={rotulo} />}
    </>
  )
}

function Item({ item, rotulo }: { item: Envio; rotulo: Rotulo }) {
  const enviada = item.situacao === 'enviado'
  return (
    <li>
      <div className="envio-topo">
        <button
          type="button"
          className="botao-texto envio-pedido"
          aria-haspopup="dialog"
          onClick={() => mudarUrl({ pedido: item.order_id })}
        >
          Pedido {item.order_id}
        </button>
        <MarcadorAtraso faixa={item.faixa_atraso} dias={item.dias_atraso} />
      </div>
      <p>
        <strong>{enviada ? 'Ação tomada' : 'Ação prevista'}:</strong> {item.acao_rotulo}.{' '}
        {enviada
          ? `Mensagem enviada ${DESTINATARIOS[item.destinatario]} (simulada).`
          : `A mensagem ${DESTINATARIOS[item.destinatario]} não saiu.`}
      </p>
      <p className="descricao">
        {[
          item.tipo_rotulo,
          rotulo('status', item.status),
          item.marca,
          item.transportadora,
          `${item.cidade}/${item.uf}`,
          item.posicao !== null && `${numero(item.posicao)}º na fila`,
        ]
          .filter(Boolean)
          .join(' · ')}
      </p>
      {!enviada && item.motivo && (
        <p className="texto-ia">
          <strong>Por que precisa de uma pessoa:</strong> {item.motivo}
        </p>
      )}
      {enviada && item.texto && (
        <details>
          <summary>Ver a mensagem{item.assunto && `: ${item.assunto}`}</summary>
          <p className="texto-ia envio-texto">{item.texto}</p>
        </details>
      )}
    </li>
  )
}
