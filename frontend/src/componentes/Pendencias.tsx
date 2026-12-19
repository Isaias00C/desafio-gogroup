import { useRef, type ReactNode } from 'react'
import { useAprovacoes } from '../aprovacoes.ts'
import { abrirCaso } from '../caso.ts'
import { numero } from '../formato.ts'
import type { Pendencia, Pendencias as Dados } from '../tipos.ts'
import { mudarUrl, useParametros } from '../url.ts'
import Decisao from './Decisao.tsx'
import DetalheCaso from './DetalheCaso.tsx'
import Paginacao from './Paginacao.tsx'
import TabelaCasos, { type Coluna } from './TabelaCasos.tsx'
import Termo from './Termo.tsx'

export const POR_PAGINA = 8

/** `ordem` é o lugar na lista do dia. */
type Linha = Pendencia & { ordem: number }

/** `regras` traz a frase de cada código de regra presente nas pendências de hoje. */
const colunas = (regras: Map<string, string>): Coluna<Linha>[] => [
  { id: 'fila', titulo: 'Fila', celula: (p) => `${numero(p.ordem)}º` },
  { id: 'codigo', titulo: 'Código', celula: (p) => (
      <button
        type="button"
        className="codigo-caso"
        data-caso={p.order_id}
        aria-haspopup="dialog"
        onClick={() => abrirCaso(p.order_id)}
      >
        {p.order_id}
        <span className="so-leitor"> ver detalhes</span>
      </button>
    ),
  },
  {
    id: 'acao',
    titulo: 'Ação e regra',
    celula: (p) => (
      <>
        {p.acao_rotulo}
        {/* Sem a frase da regra, vale o motivo completo do caso. */}
        <small className="caso-regra">{regras.get(p.regra) ?? p.motivo}</small>
        {p.outra_impressora && <span className="etiqueta etiqueta-neutra marca-impressora">Em outra impressora</span>}
      </>
    ),
  },
  {
    id: 'porque',
    titulo: (
      <>
        Lugar na fila
        <Termo id="porQue" />
      </>
    ),
    celula: (p) =>
      p.reserva_atraso ? (
        <span className="etiqueta etiqueta-reserva">Atraso longo</span>
      ) : (
        <span className="etiqueta etiqueta-valor">Maior valor</span>
      ),
  },
  {
    id: 'ia',
    titulo: (
      <>
        IA
        <Termo id="revisaoIa" />
      </>
    ),
    celula: (p) => <Revisao revisao={p.revisao_ia} />,
  },
  {
    id: 'decisao',
    titulo: 'Decisão',
    celula: (p) => <Decisao codigo={p.order_id} tipo={p.tipo} acao={p.acao} chave={p.order_id} />,
  },
]

type Props = {
  dados: Dados
  /** Vai no rodapé, ao lado da paginação. */
  link: ReactNode
}

/** O que depende de uma pessoa hoje, na ordem da fila. Aprovar e recusar ficam só no navegador. */
export default function Pendencias({ dados, link }: Props) {
  const parametros = useParametros()
  const inicio = useRef<HTMLDivElement>(null)
  const registros = useAprovacoes()

  const itens: Linha[] = dados.itens.map((item, i) => ({ ...item, ordem: i + 1 }))
  const respondidas = dados.itens.filter((p) => p.tipo === 'aprovar' && registros[p.order_id]?.decisao === p.acao).length
  const paginas = Math.max(1, Math.ceil(itens.length / POR_PAGINA))
  const pagina = Math.min(paginas, Math.max(1, Number.parseInt(parametros.get('pagina') ?? '', 10) || 1))

  function irPara(nova: number) {
    mudarUrl({ pagina: nova === 1 ? null : String(nova) })
    // Só rola se o começo da lista ficou para cima da tela.
    if ((inicio.current?.getBoundingClientRect().top ?? 0) < 0) inicio.current?.scrollIntoView({ block: 'start' })
  }

  if (dados.total === 0) {
    return (
      <div className="pilha">
        <p className="aviso">Nada depende de você hoje.</p>
        <div className="rodape-dia">{link}</div>
      </div>
    )
  }

  return (
    <div className="pilha" ref={inicio}>
      <p className="descricao" role="status">
        {respondidas > 0 && `Você já respondeu ${numero(respondidas)} de ${numero(dados.aprovar)}. `}
        Aprovar não executa nada e fica só neste navegador.
      </p>
      <TabelaCasos
        nome="Casos que dependem de você hoje"
        colunas={colunas(new Map(dados.por_regra.map((r) => [r.codigo, r.rotulo])))}
        itens={itens.slice((pagina - 1) * POR_PAGINA, pagina * POR_PAGINA)}
        chave={(p) => p.order_id}
        aoAbrir={(p) => abrirCaso(p.order_id)}
      />
      <div className="rodape-dia">
        {link}
        <Paginacao pagina={pagina} porPagina={POR_PAGINA} total={itens.length} irPara={irPara} />
      </div>
      <DetalheCaso />
    </div>
  )
}

function Revisao({ revisao }: { revisao: Pendencia['revisao_ia'] }) {
  if (!revisao) {
    return (
      <span className="revisao-ia">
        <span aria-hidden="true">—</span>
        <span className="so-leitor">Sem revisão</span>
      </span>
    )
  }
  return revisao.concorda ? (
    <span className="revisao-ia">Concorda</span>
  ) : (
    <span className="etiqueta etiqueta-discorda">Discorda</span>
  )
}
