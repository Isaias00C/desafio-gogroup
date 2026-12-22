import { useEffect, useRef } from 'react'
import { registrar, useAprovacoes } from '../aprovacoes.ts'
import { useApi } from '../api.ts'
import Consultado from '../componentes/Consultado.tsx'
import Paginacao from '../componentes/Paginacao.tsx'
import Pilulas from '../componentes/Pilulas.tsx'
import TabelaCasos, { type Coluna } from '../componentes/TabelaCasos.tsx'
import { dataHora } from '../formato.ts'
import type { Analises } from '../tipos.ts'
import { mudarUrl, paginaDe, useParametros } from '../url.ts'

const POR_PAGINA = 20
const SIMULACAO = 'simulacao:'

type Analise = Analises['itens'][number]

/** O que aconteceu com o caso que passou nas travas. Os envios são simulados. */
const COMO: Record<NonNullable<Analise['como']>, string> = {
  mensagem: 'Envio simulado',
  acompanhamento: 'Segue em acompanhamento',
  registro: 'Só registrado, sem envio',
  reembolso: 'Reembolso com envio simulado',
  encerramento: 'Pode ser encerrado como alarme falso',
}

type Tratada = {
  codigo: string
  quem: 'agente' | 'operador'
  feito: string
  quando?: string
  analise?: Analise
  aprovacao?: { chave: string; decisao: string }
}

/** Para ordenar pela hora. O que foi guardado sem hora vai para o fim. */
const instante = (quando?: string | null) => (quando ? Date.parse(quando) : 0)
const maisRecentePrimeiro = (a: Tratada, b: Tratada) => instante(b.quando) - instante(a.quando)

const COLUNAS: Coluna<Tratada>[] = [
  { id: 'codigo', titulo: 'Código', celula: (t) => t.codigo },
  {
    id: 'acao',
    titulo: 'O que foi feito',
    celula: (t) => (
      <>
        {t.feito}
        {t.analise?.cuidados?.map((cuidado) => (
          <small key={cuidado} className="caso-regra">
            {cuidado}
          </small>
        ))}
        {t.analise?.como && <small className="caso-regra">{COMO[t.analise.como]}</small>}
        {t.aprovacao && (
          <small className="caso-regra">
            Ação aprovada{t.aprovacao.chave.startsWith(SIMULACAO) && ', em um caso da simulação'}
          </small>
        )}
        {t.analise?.mensagem && (
          <details className="recolhido">
            <summary>
              Ver a mensagem<span className="so-leitor"> do caso {t.codigo}</span>
            </summary>
            <div className="caso-mensagem">
              <p>
                <strong>Assunto:</strong> {t.analise.mensagem.assunto}
              </p>
              <p className="caso-mensagem-texto">{t.analise.mensagem.texto}</p>
            </div>
          </details>
        )}
      </>
    ),
  },
  {
    id: 'decisao',
    titulo: 'Quem tratou',
    celula: ({ codigo, quem, aprovacao, analise }) =>
      quem === 'agente' ? (
        <>
          <span className="etiqueta etiqueta-ia">Agente de IA</span>
          {analise?.origem && (
            <small className="caso-regra">{analise.origem === 'politica' ? 'Pela política' : 'Análise individual'}</small>
          )}
        </>
      ) : (
        <>
          <span className="etiqueta etiqueta-neutra">Operador</span>
          {aprovacao && (
            <button type="button" className="botao" onClick={() => registrar(aprovacao.chave, aprovacao.decisao, null)}>
              Desfazer<span className="so-leitor"> {codigo}</span>
            </button>
          )}
        </>
      ),
  },
  { id: 'dia', titulo: 'Quando', celula: (t) => (t.quando ? dataHora(t.quando) : '—') },
]

/** As exceções já tratadas, pelo agente de IA ou pelo operador. */
export default function IaFez() {
  const parametros = useParametros()
  const pedido = parametros.get('quem')
  const quem = pedido === 'agente' || pedido === 'operador' ? pedido : null
  const pagina = quem === 'operador' ? 1 : paginaDe(parametros, 'pag_ia')
  const inicio = useRef<HTMLDivElement>(null)
  const consulta = useApi<Analises>(`/api/analises?situacao=passou&por_pagina=${POR_PAGINA}&pagina=${pagina}`)

  // O que o operador aprovou fica só neste navegador; entra na lista pela hora em que aprovou.
  const doOperador: Tratada[] = Object.entries(useAprovacoes())
    .filter(([, r]) => r.situacao === 'aprovada')
    .map(([chave, r]) => ({
      codigo: chave.replace(SIMULACAO, ''),
      quem: 'operador' as const,
      feito: r.rotulo ?? r.decisao.replaceAll('_', ' '),
      quando: r.quando,
      aprovacao: { chave, decisao: r.decisao },
    }))
    .sort(maisRecentePrimeiro)

  // A linha desfeita some com o botão: o foco vai para a lista, não para o começo da página.
  const aprovadas = doOperador.length
  const antesAprovadas = useRef(aprovadas)
  useEffect(() => {
    if (aprovadas < antesAprovadas.current && document.activeElement === document.body) {
      inicio.current?.focus({ preventScroll: true })
    }
    antesAprovadas.current = aprovadas
  }, [aprovadas])

  function irPara(nova: number) {
    mudarUrl({ pag_ia: nova === 1 ? null : String(nova) })
    // Só rola se o começo da lista ficou para cima da tela.
    if ((inicio.current?.getBoundingClientRect().top ?? 0) < 0) inicio.current?.scrollIntoView({ block: 'start' })
  }

  return (
    <div className="tela" ref={inicio} tabIndex={-1}>
      <h2 className="titulo-dia">Exceções tratadas</h2>
      <p className="nota">
        Nada chega de verdade a ninguém: os envios são simulados. O que o operador aprova fica só neste navegador.
      </p>
      <Consultado consulta={consulta} altura="30rem">
        {({ total, itens, anterior_em }) => {
          const doAgente: Tratada[] = itens.map((a) => ({
            codigo: a.order_id,
            quem: 'agente',
            feito: a.acao_rotulo ?? 'Sem ação recomendada',
            quando: a.feito_em,
            analise: a,
          }))
          // A API pagina só o que é do agente. Cada aprovação cai na página que cobre a hora dela.
          const naPagina = doOperador.filter((t) => {
            const quando = instante(t.quando)
            const depoisDaAnterior = pagina === 1 || quando <= instante(anterior_em)
            const antesDaProxima = pagina * POR_PAGINA >= total || quando > instante(itens.at(-1)?.feito_em)
            return depoisDaAnterior && antesDaProxima
          })
          const linhas =
            quem === 'operador'
              ? doOperador
              : quem === 'agente'
                ? doAgente
                : [...naPagina, ...doAgente].sort(maisRecentePrimeiro)
          const paginaInexistente = pagina > 1 && itens.length === 0 && total > 0
          return (
            <div className="pilha">
              <Pilulas
                nome="Quem tratou"
                opcoes={[
                  { id: null, rotulo: 'Todas', total: total + doOperador.length },
                  { id: 'agente', rotulo: 'Agente de IA', total },
                  { id: 'operador', rotulo: 'Operador', total: doOperador.length },
                ]}
                ativa={quem}
                escolher={(id) => mudarUrl({ quem: id, pag_ia: null })}
              />
              {paginaInexistente ? (
                <div className="aviso">
                  <p>Esta página da lista não existe.</p>
                  <button type="button" className="botao" onClick={() => irPara(1)}>
                    Ir para a primeira
                  </button>
                </div>
              ) : linhas.length === 0 ? (
                <p className="aviso">Nenhuma exceção tratada aqui.</p>
              ) : (
                <TabelaCasos
                  nome="Exceções tratadas"
                  colunas={COLUNAS}
                  itens={linhas}
                  chave={(t) => t.codigo}
                  // O agente e o operador podem ter tratado o mesmo pedido.
                  linha={(t) => `${t.quem}:${t.aprovacao?.chave ?? t.codigo}`}
                />
              )}
              {quem !== 'operador' && total > POR_PAGINA && !paginaInexistente && (
                <div className="rodape-dia">
                  <Paginacao pagina={pagina} porPagina={POR_PAGINA} total={total} irPara={irPara} />
                </div>
              )}
            </div>
          )
        }}
      </Consultado>
    </div>
  )
}
