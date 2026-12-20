import { useApi } from '../api.ts'
import AnalisesDaIA from '../componentes/AnalisesDaIA.tsx'
import AprovadosPorVoce from '../componentes/AprovadosPorVoce.tsx'
import AtendidosAgente from '../componentes/AtendidosAgente.tsx'
import { numero } from '../formato.ts'
import type { CasosAtendidos } from '../tipos.ts'
import { paginaDe, useParametros } from '../url.ts'

const POR_PAGINA = 8

export default function IaFez() {
  const pagina = paginaDe(useParametros(), 'pag_agente')
  const atendidos = useApi<CasosAtendidos>(`/api/acompanhamento/casos?pagina=${pagina}&por_pagina=${POR_PAGINA}`)
  const total = atendidos.dados?.total

  return (
    <div className="tela">
      <h2 className="titulo-dia">Exceções tratadas</h2>
      <AprovadosPorVoce />
      <AnalisesDaIA />
      <section className="pilha secao-agente" aria-labelledby="titulo-agente">
        <h3 id="titulo-agente">
          Envios simulados com o agente de IA{total !== undefined && ` (${numero(total)})`}
        </h3>
        <AtendidosAgente consulta={atendidos} pagina={pagina} porPagina={POR_PAGINA} />
      </section>
    </div>
  )
}
