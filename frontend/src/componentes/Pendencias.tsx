import { useEffect, useRef, type ReactNode } from 'react'
import { foiAprovado, useAprovacoes } from '../aprovacoes.ts'
import { abrirCaso } from '../caso.ts'
import { numero, plural } from '../formato.ts'
import { nomeDaTrava } from '../travas.ts'
import type { Pendencia, Pendencias as Dados } from '../tipos.ts'
import { mudarUrl, paginaDe, useParametros } from '../url.ts'
import Decisao from './Decisao.tsx'
import CasoAberto from './DetalheCaso.tsx'
import Link from './Link.tsx'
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
  if (caso.reserva_atraso) return <span className="etiqueta etiqueta-reserva">Atraso longo</span>
  return <span className="etiqueta etiqueta-neutra">{caso.do_plano ? 'Plano do agente' : 'Maior valor'}</span>
}

const ESFORCOS = { simples: 'Simples', media: 'Médio', complexa: 'Complexo' }

/** O asterisco marca a estimativa do código, nas análises feitas antes de a IA classificar. */
function esforco({ complexidade, complexidade_origem }: Linha) {
  if (!complexidade) return '—'
  return ESFORCOS[complexidade] + (complexidade_origem === 'estimativa' ? '*' : '')
}

const CONFIANCA = { alta: 'alta', media: 'média', baixa: 'baixa' }

/** De onde veio a decisão da IA que está na coluna "Ação". */
function QuemDecidiu({ analise_ia: analise }: Linha) {
  if (!analise) return 'Aguardando o agente'
  return (
    <>
      {analise.origem === 'politica' ? 'IA, pela política' : 'IA, só deste caso'}
      {analise.confianca && <small className="caso-regra">Confiança {CONFIANCA[analise.confianca]}</small>}
    </>
  )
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
    id: 'esforco',
    titulo: (
      <>
        Esforço
        <Termo id="esforco" />
      </>
    ),
    celula: esforco,
  },
  {
    id: 'porque',
    titulo: (
      <>
        Motivo da permanência na lista
        <Termo id="porQue" />
      </>
    ),
    celula: (c) => <PorQue caso={c} />,
  },
  { id: 'ia', titulo: 'Quem decidiu a ação', celula: (c) => <QuemDecidiu {...c} /> },
  {
    id: 'decisao',
    titulo: 'Decisão',
    celula: (c) => (
      <Decisao codigo={c.order_id} tipo={c.tipo} acao={c.acao} acaoRotulo={c.acao_rotulo} chave={c.order_id} />
    ),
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
    const linha = document.querySelector<HTMLElement>(`[data-caso="${CSS.escape(antes)}"]`)
    // O caso aprovado na janela já não tem linha: o foco fica na lista.
    ;(linha ?? inicio.current)?.focus()
  }, [aberto])

  const aprovacoes = useAprovacoes()
  // O aprovado sai daqui e passa para "Exceções tratadas"; `ordem` continua sendo o lugar na lista do dia.
  const itens: Linha[] = dados.itens
    .map((item, i) => ({ ...item, ordem: i + 1 }))
    .filter((c) => !foiAprovado(aprovacoes, c.order_id, c.acao))
  const aprovados = dados.itens.length - itens.length
  const antesAprovados = useRef(aprovados)

  // A linha aprovada na lista some com o botão: o foco vai para a lista, não para o começo da página.
  useEffect(() => {
    if (aprovados > antesAprovados.current && !aberto) inicio.current?.focus({ preventScroll: true })
    antesAprovados.current = aprovados
  }, [aprovados, aberto])

  const paginas = Math.max(1, Math.ceil(itens.length / POR_PAGINA))
  const pagina = Math.min(paginas, paginaDe(parametros, 'pagina'))
  const naPagina = itens.slice((pagina - 1) * POR_PAGINA, pagina * POR_PAGINA)

  function irPara(nova: number) {
    mudarUrl({ pagina: nova === 1 ? null : String(nova) })
    // Só rola se o começo da lista ficou para cima da tela.
    if ((inicio.current?.getBoundingClientRect().top ?? 0) < 0) inicio.current?.scrollIntoView({ block: 'start' })
  }

  return (
    <div className="pilha" ref={inicio} tabIndex={-1}>
      {aprovados > 0 && (
        <p className="aviso" role="status">
          Você aprovou {plural(aprovados, 'caso', 'casos')}. <Link href="?aba=ia">Ver em Exceções tratadas</Link>
        </p>
      )}
      {itens.length === 0 ? (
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
