import { useRef } from 'react'
import { useApi } from '../api.ts'
import BarraFiltros from '../componentes/BarraFiltros.tsx'
import Consultado from '../componentes/Consultado.tsx'
import DetalhePedido from '../componentes/DetalhePedido.tsx'
import EscolhaLista from '../componentes/EscolhaLista.tsx'
import {
  GRUPOS_FILTRO,
  lerOrdem,
  limparFiltros,
  TAMANHOS,
  temFiltro,
  verTodos,
} from '../componentes/filtros.ts'
import Paginacao from '../componentes/Paginacao.tsx'
import { useRotulo } from '../componentes/rotulo.ts'
import TabelaExcecoes from '../componentes/TabelaExcecoes.tsx'
import { numero, plural } from '../formato.ts'
import type { ListaExcecoes, Resumo } from '../tipos.ts'
import { mudarUrl, useParametros } from '../url.ts'

export default function Excecoes() {
  const parametros = useParametros()
  const inicio = useRef<HTMLDivElement>(null)
  const { filtros, rotulo } = useRotulo()
  const resumo = useApi<Resumo>('/api/resumo')

  const { campo, direcao } = lerOrdem(parametros)
  const todos = verTodos(parametros)
  const pagina = Math.max(1, Number.parseInt(parametros.get('pagina') ?? '', 10) || 1)
  const porPagina = TAMANHOS.find((n) => String(n) === parametros.get('por_pagina')) ?? TAMANHOS[0]

  const consulta = new URLSearchParams({
    pagina: String(pagina),
    por_pagina: String(porPagina),
    ordenar: campo,
    direcao,
  })
  for (const nome of ['busca', ...GRUPOS_FILTRO.map((g) => g.id)]) {
    const valor = parametros.get(nome)
    if (valor) consulta.set(nome, valor)
  }
  if (!todos) consulta.set('tratar_hoje', 'true')
  const lista = useApi<ListaExcecoes>(`/api/excecoes?${consulta}`)

  function irPara(nova: number) {
    mudarUrl({ pagina: nova === 1 ? null : String(nova) })
    inicio.current?.scrollIntoView({ block: 'start' })
  }

  const aberto = parametros.get('pedido')

  return (
    <>
      <EscolhaLista resumo={resumo.dados} />
      <BarraFiltros consulta={filtros} />
      <div ref={inicio} />
      <Consultado consulta={lista} altura="40rem">
        {(dados) =>
          dados.itens.length === 0 ? (
            <Vazio
              total={dados.total}
              todos={todos}
              filtrado={temFiltro(parametros)}
              voltar={() => irPara(1)}
            />
          ) : (
            <>
              <p className="contagem" role="status">
                <strong>{plural(dados.total, 'pedido', 'pedidos')}</strong>, mostrando de{' '}
                {numero((dados.pagina - 1) * dados.por_pagina + 1)} a{' '}
                {numero((dados.pagina - 1) * dados.por_pagina + dados.itens.length)}
              </p>
              <TabelaExcecoes itens={dados.itens} campo={campo} direcao={direcao} rotulo={rotulo} />
              <Paginacao pagina={pagina} paginas={Math.ceil(dados.total / porPagina)} irPara={irPara}>
                <label>
                  Por página
                  <select
                    value={porPagina}
                    onChange={(e) => mudarUrl({ pagina: null, por_pagina: e.target.value })}
                  >
                    {TAMANHOS.map((n) => (
                      <option key={n}>{n}</option>
                    ))}
                  </select>
                </label>
              </Paginacao>
            </>
          )
        }
      </Consultado>
      {aberto && <DetalhePedido key={aberto} pedido={aberto} rotulo={rotulo} />}
    </>
  )
}

type VazioProps = { total: number; todos: boolean; filtrado: boolean; voltar: () => void }

function Vazio({ total, todos, filtrado, voltar }: VazioProps) {
  if (total > 0) {
    return (
      <div className="aviso">
        <p>Esta página da lista não existe.</p>
        <button type="button" className="botao" onClick={voltar}>
          Ir para a primeira
        </button>
      </div>
    )
  }
  return (
    <div className="aviso">
      <p>
        {todos ? 'Nenhum pedido encontrado' : 'Nenhum pedido de hoje'}
        {filtrado && ' com esses filtros'}.
      </p>
      <div className="acoes">
        {!todos && (
          <button type="button" className="botao" onClick={() => mudarUrl({ pagina: null, ver: 'todos' })}>
            Procurar em todos os casos
          </button>
        )}
        {filtrado && (
          <button type="button" className="botao" onClick={limparFiltros}>
            Limpar filtros
          </button>
        )}
      </div>
    </div>
  )
}
