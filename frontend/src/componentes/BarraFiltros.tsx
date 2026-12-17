import { useEffect, useState } from 'react'
import type { Consulta } from '../api.ts'
import { numero } from '../formato.ts'
import type { Filtros } from '../tipos.ts'
import { mudarUrl, useParametros } from '../url.ts'
import {
  GRUPOS_FILTRO,
  lerOrdem,
  limparFiltros,
  ORDENS,
  ordenarPor,
  temFiltro,
  verTodos,
  type CampoOrdem,
} from './filtros.ts'

export default function BarraFiltros({ consulta }: { consulta: Consulta<Filtros> }) {
  const parametros = useParametros()
  const [abertos, setAbertos] = useState(false)
  const todosOsCasos = verTodos(parametros)
  const usados = GRUPOS_FILTRO.filter((g) => parametros.get(g.id)).length
  const { campo, direcao } = lerOrdem(parametros)

  return (
    <div className="filtros">
      <div className="filtros-linha">
        <button
          type="button"
          className="botao so-celular"
          aria-expanded={abertos}
          aria-controls="filtros-opcoes"
          onClick={() => setAbertos(!abertos)}
        >
          Filtros e ordem{usados > 0 && ` (${usados})`}
        </button>
        <CampoBusca valor={parametros.get('busca') ?? ''} />
        {temFiltro(parametros) && (
          <button type="button" className="botao-texto" onClick={limparFiltros}>
            Limpar filtros
          </button>
        )}
      </div>
      <div id="filtros-opcoes" className="filtros-opcoes" data-abertos={abertos}>
        {GRUPOS_FILTRO.map(({ id, rotulo, todos }) => {
          const valor = parametros.get(id) ?? ''
          const opcoes = consulta.dados?.[id] ?? []
          return (
            <label key={id}>
              {rotulo}
              <select
                value={valor}
                disabled={!consulta.dados}
                data-usado={valor !== ''}
                onChange={(e) => mudarUrl({ pagina: null, [id]: e.target.value })}
              >
                <option value="">{todos}</option>
                {valor && !opcoes.some((o) => o.codigo === valor) && <option value={valor}>{valor}</option>}
                {opcoes.map((o) => (
                  <option key={o.codigo} value={o.codigo}>
                    {o.rotulo}
                    {/* A contagem da API é sobre todos os casos. */}
                    {todosOsCasos && ` (${numero(o.quantidade)})`}
                  </option>
                ))}
              </select>
            </label>
          )
        })}
        {/* Sem o cabeçalho da tabela, as telas menores ordenam por aqui. */}
        <label className="so-blocos">
          Ordenar por
          <select value={campo} onChange={(e) => ordenarPor(e.target.value as CampoOrdem)}>
            {Object.entries(ORDENS).map(([id, ordem]) => (
              <option key={id} value={id}>
                {ordem.rotulo}
              </option>
            ))}
          </select>
        </label>
        <label className="so-blocos">
          Direção
          <select
            value={direcao}
            onChange={(e) => ordenarPor(campo, e.target.value === 'asc' ? 'asc' : 'desc')}
          >
            <option value="asc">Crescente</option>
            <option value="desc">Decrescente</option>
          </select>
        </label>
      </div>
      {consulta.erro && (
        <p className="descricao" role="alert">
          As opções dos filtros não carregaram.{' '}
          <button type="button" className="botao-texto" onClick={consulta.tentarDeNovo}>
            Tentar de novo
          </button>
        </p>
      )}
    </div>
  )
}

function CampoBusca({ valor }: { valor: string }) {
  const [texto, setTexto] = useState(valor)
  const [anterior, setAnterior] = useState(valor)
  // A busca também muda por fora: botão voltar do navegador ou "Limpar filtros".
  if (valor !== anterior) {
    setAnterior(valor)
    if (valor !== texto.trim()) setTexto(valor)
  }

  useEffect(() => {
    if (texto.trim() === valor) return
    const espera = setTimeout(() => mudarUrl({ pagina: null, busca: texto.trim() }, 'substituir'), 300)
    return () => clearTimeout(espera)
  }, [texto, valor])

  return (
    <input
      type="search"
      className="busca"
      aria-label="Buscar por pedido, produto ou cidade"
      placeholder="Pedido, produto ou cidade"
      value={texto}
      onChange={(e) => setTexto(e.target.value)}
    />
  )
}
