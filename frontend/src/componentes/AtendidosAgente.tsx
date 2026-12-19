import { useRef } from 'react'
import type { Consulta } from '../api.ts'
import type { CasoAtendido, CasosAtendidos, Origem } from '../tipos.ts'
import { mudarUrl } from '../url.ts'
import Consultado from './Consultado.tsx'
import Paginacao from './Paginacao.tsx'
import TabelaCasos, { type Coluna } from './TabelaCasos.tsx'
import Termo from './Termo.tsx'

const LEITURAS: Record<Origem, { rotulo: string; classe: string }> = {
  ia: { rotulo: 'Agente de IA', classe: 'etiqueta-ia' },
  regra: { rotulo: 'Regra', classe: 'etiqueta-neutra' },
}

const colunas: Coluna<CasoAtendido>[] = [
  { id: 'codigo', titulo: 'Código', celula: (c) => c.order_id },
  { id: 'acao', titulo: 'Ação', celula: (c) => c.acao_rotulo },
  { id: 'situacao', titulo: 'Situação', celula: (c) => c.situacao_rotulo },
  {
    id: 'passo',
    titulo: 'Último passo',
    celula: (c) =>
      // Em caso encerrado, o passo só repetiria a situação.
      c.estado === 'encerrado'
        ? null
        : (c.ultimo_passo_rotulo ?? (
            <>
              <span aria-hidden="true">—</span>
              <span className="so-leitor">Nenhum passo ainda</span>
            </>
          )),
  },
  {
    id: 'leitura',
    titulo: (
      <>
        Leitura
        <Termo id="leituraDoCaso" />
      </>
    ),
    celula: (c) => <span className={`etiqueta ${LEITURAS[c.leitura].classe}`}>{LEITURAS[c.leitura].rotulo}</span>,
  },
]

type Props = { consulta: Consulta<CasosAtendidos>; pagina: number; porPagina: number }

/** As exceções que o agente acompanha sozinho (simulado). Só para ver: não há o que decidir aqui. */
export default function AtendidosAgente({ consulta, pagina, porPagina }: Props) {
  const inicio = useRef<HTMLDivElement>(null)

  function irPara(nova: number) {
    mudarUrl({ pag_agente: nova === 1 ? null : String(nova) })
    // Só rola se o começo da lista ficou para cima da tela.
    if ((inicio.current?.getBoundingClientRect().top ?? 0) < 0) inicio.current?.scrollIntoView({ block: 'start' })
  }

  return (
    <div className="pilha" ref={inicio}>
      <p className="alerta">
        <strong>É uma simulação.</strong> Nenhuma mensagem sai de verdade. A situação é a do último dia simulado.
      </p>
      <Consultado consulta={consulta} altura="30rem">
        {({ total, itens }) => {
          if (total === 0) return <p className="aviso">O agente não está acompanhando nenhum caso.</p>
          if (itens.length === 0) {
            return (
              <div className="aviso">
                <p>Esta página da lista não existe.</p>
                <button type="button" className="botao" onClick={() => irPara(1)}>
                  Ir para a primeira
                </button>
              </div>
            )
          }
          // Sem nenhum passo para mostrar nesta página, a coluna sai.
          const comPasso = itens.some((c) => c.estado !== 'encerrado' && c.ultimo_passo_rotulo)
          return (
            <div className="pilha">
              <TabelaCasos
                nome="Casos atendidos pelo agente de IA"
                classe="tabela-atendidos"
                colunas={comPasso ? colunas : colunas.filter((c) => c.id !== 'passo')}
                itens={itens}
                chave={(c) => c.order_id}
              />
              <div className="rodape-dia">
                <Paginacao
                  nome="Páginas dos casos do agente"
                  pagina={pagina}
                  porPagina={porPagina}
                  total={total}
                  irPara={irPara}
                />
              </div>
            </div>
          )
        }}
      </Consultado>
    </div>
  )
}
