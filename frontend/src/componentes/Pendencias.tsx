import { useEffect, useRef, type ReactNode } from 'react'
import { abrirCaso } from '../caso.ts'
import { numero } from '../formato.ts'
import { nomeDaTrava } from '../travas.ts'
import type { Pendencia, Pendencias as Dados } from '../tipos.ts'
import { mudarUrl, paginaDe, useParametros } from '../url.ts'
import Decisao from './Decisao.tsx'
import CasoAberto from './DetalheCaso.tsx'
import Paginacao from './Paginacao.tsx'
import TabelaCasos, { type Coluna } from './TabelaCasos.tsx'
import Termo from './Termo.tsx'

export const POR_PAGINA = 8

/** `ordem` é o lugar na lista do dia. */
type Linha = Pendencia & { ordem: number }

/** O nome da trava que barrou; sem trava, o que pôs o caso na lista de hoje. */
function PorQue({ caso }: { caso: Linha }) {
  const [trava, ...outras] = caso.analise_ia?.travas ?? []
  if (trava) {
    return (
      <span className="etiqueta etiqueta-quebra etiqueta-trava">
        {nomeDaTrava(trava)}
        {outras.length > 0 && ` +${numero(outras.length)}`}
      </span>
    )
  }
  return caso.reserva_atraso ? (
    <span className="etiqueta etiqueta-reserva">Atraso longo</span>
  ) : (
    <span className="etiqueta etiqueta-neutra">Maior valor</span>
  )
}

/** O que a IA achou da ação da regra. */
function opiniao({ analise_ia: analise }: Linha) {
  if (!analise) return 'Aguardando'
  if (analise.concorda_com_regra === true) return 'Concorda'
  if (analise.concorda_com_regra === false) return 'Discorda'
  return '—'
}

const colunas: Coluna<Linha>[] = [
  { id: 'fila', titulo: 'Fila', celula: (c) => `${numero(c.ordem)}º` },
  {
    id: 'codigo',
    titulo: 'Código',
    celula: (c) => (
      <button type="button" className="abrir-caso" data-caso={c.order_id} aria-haspopup="dialog">
        {c.order_id}
      </button>
    ),
  },
  { id: 'acao', titulo: 'Ação', celula: (c) => c.acao_rotulo },
  {
    id: 'porque',
    titulo: (
      <>
        Por que
        <Termo id="porQue" />
      </>
    ),
    celula: (c) => <PorQue caso={c} />,
  },
  { id: 'ia', titulo: 'IA', celula: opiniao },
  {
    id: 'decisao',
    titulo: 'Decisão',
    celula: (c) => <Decisao codigo={c.order_id} tipo={c.tipo} acao={c.acao} chave={c.order_id} />,
  },
]

type Props = {
  dados: Dados
  /** Vai no rodapé, abaixo da lista. */
  link: ReactNode
}

/** A lista de hoje. O caso clicado abre numa janela sobre ela. */
export default function Pendencias({ dados, link }: Props) {
  const parametros = useParametros()
  const inicio = useRef<HTMLDivElement>(null)
  const aberto = parametros.get('caso')
  const anterior = useRef(aberto)

  // Ao fechar o caso, o foco que sumiu com a janela vai para a linha de onde saiu.
  useEffect(() => {
    const antes = anterior.current
    anterior.current = aberto
    if (!antes || aberto) return
    document.querySelector<HTMLElement>(`[data-caso="${CSS.escape(antes)}"]`)?.focus()
  }, [aberto])

  const itens: Linha[] = dados.itens.map((item, i) => ({ ...item, ordem: i + 1 }))
  const paginas = Math.max(1, Math.ceil(itens.length / POR_PAGINA))
  const pagina = Math.min(paginas, paginaDe(parametros, 'pagina'))
  const naPagina = itens.slice((pagina - 1) * POR_PAGINA, pagina * POR_PAGINA)

  function irPara(nova: number) {
    mudarUrl({ pagina: nova === 1 ? null : String(nova) })
    // Só rola se o começo da lista ficou para cima da tela.
    if ((inicio.current?.getBoundingClientRect().top ?? 0) < 0) inicio.current?.scrollIntoView({ block: 'start' })
  }

  return (
    <div className="pilha" ref={inicio}>
      {dados.total === 0 ? (
        <p className="aviso">Nada depende de você hoje.</p>
      ) : (
        <TabelaCasos
          nome="Exceções em aberto, na ordem da fila"
          classe="tabela-abertas"
          colunas={colunas}
          itens={naPagina}
          chave={(c) => c.order_id}
          abrir={(c) => abrirCaso(c.order_id)}
        />
      )}
      <Paginacao pagina={pagina} porPagina={POR_PAGINA} total={itens.length} irPara={irPara} />
      <div className="rodape-dia">
        {link}
        {dados.aprovar > 0 && <small>Aprovar ou recusar fica só neste navegador.</small>}
      </div>
      {aberto && <CasoAberto key={aberto} pedido={aberto} />}
    </div>
  )
}
