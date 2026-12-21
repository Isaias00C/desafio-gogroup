import { useEffect } from 'react'
import { ABAS, ABAS_ANTIGAS, ABAS_EM_RESULTADOS, PERFIS, primeiraAba } from './abas/lista.ts'
import { useApi } from './api.ts'
import Abas from './componentes/Abas.tsx'
import AvisoRegras from './componentes/AvisoRegras.tsx'
import BotaoTema from './componentes/BotaoTema.tsx'
import Inicio from './componentes/Inicio.tsx'
import Link from './componentes/Link.tsx'
import Protecao from './componentes/Protecao.tsx'
import { data } from './formato.ts'
import type { Resumo } from './tipos.ts'
import { mudarUrl, useParametros } from './url.ts'

// Parâmetros da antiga lista de pedidos. Um link com eles e sem `aba` cai em "Exceções em aberto".
const DA_LISTA = [
  ...['ver', 'pedido', 'busca', 'ordenar', 'direcao', 'pagina', 'por_pagina'],
  ...['tipo', 'status', 'marca', 'transportadora', 'uf', 'decisao'],
]

export default function App() {
  const parametros = useParametros()
  const pedida = parametros.get('aba')
  const linkAntigo = pedida ? ABAS_ANTIGAS.includes(pedida) : DA_LISTA.some((nome) => parametros.has(nome))
  // Sem aba na URL, fica a tela de escolha. O perfil é o da aba aberta.
  // A lista "Com o agente de IA" saiu de "Exceções em aberto" para "Exceções tratadas".
  const listaDoAgente = pedida === 'dia' && parametros.get('lista') === 'agente'
  const unida = pedida !== null && ABAS_EM_RESULTADOS.includes(pedida)
  const atual = ABAS.find((aba) => aba.id === (linkAntigo ? 'dia' : listaDoAgente ? 'ia' : unida ? 'resultados' : pedida))
  const abas = ABAS.filter((aba) => aba.perfil === atual?.perfil)
  // Um perfil com uma tela só dispensa as abas.
  const comAbas = abas.length > 1
  const resumo = useApi<Resumo>('/api/resumo')

  useEffect(() => {
    if (!linkAntigo) return
    const nomes = [...new URLSearchParams(window.location.search).keys()]
    mudarUrl({ ...Object.fromEntries(nomes.map((nome) => [nome, null])), aba: 'dia' }, 'substituir')
  }, [linkAntigo])

  useEffect(() => {
    if (listaDoAgente) mudarUrl({ aba: 'ia', lista: null }, 'substituir')
  }, [listaDoAgente])

  useEffect(() => {
    if (unida) mudarUrl({ aba: 'resultados' }, 'substituir')
  }, [unida])

  function abrir(id: string) {
    if (id === atual?.id) return
    const daAba = ['pagina', 'pag_sim', 'lista', 'aprovacao', 'grupo', 'dia_teto', 'pag_lib', 'caso', 'trava', 'quem', 'pag_ia', 'medida']
    mudarUrl({ ...Object.fromEntries(daAba.map((nome) => [nome, null])), aba: id })
  }

  return (
    <>
      <header className={atual ? 'topo' : 'topo topo-inicio'}>
        <div className="largura">
          <div className="topo-titulo">
            <div>
              <h1>
                <Link href={window.location.pathname}>Exceções de pedidos</Link>
              </h1>
              {resumo.dados && <p>Situação em {data(resumo.dados.data_referencia)}</p>}
            </div>
            <div className="topo-controles">
              {atual && (
                <div className="perfis" role="group" aria-label="Perfil">
                  {PERFIS.map((perfil) => (
                    <button
                      key={perfil.id}
                      type="button"
                      aria-pressed={perfil.id === atual.perfil}
                      onClick={() => perfil.id !== atual.perfil && abrir(primeiraAba(perfil.id).id)}
                    >
                      {perfil.rotulo}
                    </button>
                  ))}
                </div>
              )}
              <BotaoTema />
            </div>
          </div>
          {atual && comAbas && (
            <nav>
              <Abas
                nome="Seções"
                opcoes={abas}
                ativa={atual.id}
                escolher={abrir}
                prefixo="aba"
                painel="painel"
              />
            </nav>
          )}
        </div>
      </header>
      <main className="largura">
        <AvisoRegras />
        {atual ? (
          <div id="painel" {...(comAbas && { role: 'tabpanel', 'aria-labelledby': `aba-${atual.id}` })}>
            <Protecao key={atual.id}>
              <atual.Conteudo />
            </Protecao>
          </div>
        ) : (
          <Inicio />
        )}
      </main>
    </>
  )
}
