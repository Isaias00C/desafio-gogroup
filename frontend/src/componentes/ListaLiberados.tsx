import { useRef } from 'react'
import { useApi } from '../api.ts'
import { numero } from '../formato.ts'
import type { DiaDoTeto, Liberado, Liberados } from '../tipos.ts'
import { mudarUrl, useParametros } from '../url.ts'
import Consultado from './Consultado.tsx'
import { nomeDoDiaDoTeto } from './diaDoTeto.ts'
import ExecucaoDoCaso from './ExecucaoDoCaso.tsx'
import IndicadorIA, { AnalisadosIA } from './IndicadorIA.tsx'
import Paginacao from './Paginacao.tsx'
import Pilulas from './Pilulas.tsx'
import TabelaCasos, { type Coluna } from './TabelaCasos.tsx'

const POR_PAGINA = 10

const COLUNAS: Coluna<Liberado>[] = [
  { id: 'codigo', titulo: 'Código', celula: (c) => c.order_id },
  {
    id: 'acao',
    titulo: 'Ação',
    celula: (c) => (
      <>
        {c.acao_rotulo}
        {c.outra_impressora && <span className="etiqueta etiqueta-neutra marca-impressora">Em outra impressora</span>}
        <IndicadorIA analise={c.analise_ia} />
      </>
    ),
  },
  { id: 'dia', titulo: 'Dia', celula: (c) => nomeDoDiaDoTeto(c.dia, c.data) },
  {
    id: 'execucao',
    titulo: 'O que o agente fez',
    celula: (c) => <ExecucaoDoCaso pedido={c.order_id} execucao={c.execucao} />,
  },
]

const inteiroPositivo = (texto: string | null) => Math.max(0, Number.parseInt(texto ?? '', 10) || 0)

/** Os pedidos que a IA passou nas travas, por dia do teto. O dia e a página ficam na URL. */
export default function ListaLiberados({ dias }: { dias: DiaDoTeto[] }) {
  const parametros = useParametros()
  const dia = inteiroPositivo(parametros.get('dia_teto')) || null
  const pagina = inteiroPositivo(parametros.get('pag_lib')) || 1
  const inicio = useRef<HTMLDivElement>(null)
  const consulta = useApi<Liberados>(
    `/api/liberados?por_pagina=${POR_PAGINA}&pagina=${pagina}${dia ? `&dia=${dia}` : ''}`,
  )
  const todos = dias.reduce((soma, d) => soma + d.quantidade, 0)

  function irPara(nova: number) {
    mudarUrl({ pag_lib: nova === 1 ? null : String(nova) })
    // Só rola se o começo da lista ficou para cima da tela.
    if ((inicio.current?.getBoundingClientRect().top ?? 0) < 0) inicio.current?.scrollIntoView({ block: 'start' })
  }

  return (
    <div className="pilha" ref={inicio}>
      <h3>Quais pedidos a IA fez sem aprovação</h3>
      <Pilulas
        nome="Dia do teto"
        opcoes={[
          { id: null, rotulo: 'Todos os dias', total: todos },
          ...dias.map((d) => ({ id: String(d.dia), rotulo: nomeDoDiaDoTeto(d.dia, d.data), total: d.quantidade })),
        ]}
        ativa={dia === null ? null : String(dia)}
        escolher={(id) => mudarUrl({ dia_teto: id, pag_lib: null })}
      />
      <Consultado consulta={consulta} altura="24rem">
        {(dados) =>
          dados.total === 0 ? (
            <p className="aviso">Nenhum pedido passou nas travas neste dia.</p>
          ) : dados.itens.length === 0 ? (
            <div className="aviso">
              <p>Esta página da lista não existe.</p>
              <button type="button" className="botao" onClick={() => irPara(1)}>
                Ir para a primeira
              </button>
            </div>
          ) : (
            <div className="pilha">
              {dados.executados_pela_ia !== undefined && (
                <p className="descricao">
                  O agente de IA já executou <strong>{numero(dados.executados_pela_ia)}</strong> de{' '}
                  {numero(dados.total)} que passaram nas travas.
                </p>
              )}
              <AnalisadosIA analisados={dados.analisados_ia} total={dados.total} />
              <TabelaCasos
                nome={`Pedidos que passaram nas travas, ${numero(dados.total)} no total`}
                colunas={COLUNAS}
                itens={dados.itens}
                chave={(c) => c.order_id}
              />
              <div className="rodape-dia">
                <Paginacao
                  nome="Páginas dos pedidos"
                  pagina={pagina}
                  porPagina={POR_PAGINA}
                  total={dados.total}
                  irPara={irPara}
                />
              </div>
            </div>
          )
        }
      </Consultado>
    </div>
  )
}
