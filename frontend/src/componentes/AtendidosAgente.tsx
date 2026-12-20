import { useRef } from 'react'
import type { Consulta } from '../api.ts'
import { numero, plural } from '../formato.ts'
import type { CasoAtendido, CasosAtendidos, Origem } from '../tipos.ts'
import { mudarUrl } from '../url.ts'
import Consultado from './Consultado.tsx'
import ExecucaoDoCaso from './ExecucaoDoCaso.tsx'
import IndicadorIA, { AnalisadosIA } from './IndicadorIA.tsx'
import Paginacao from './Paginacao.tsx'
import TabelaCasos, { type Coluna } from './TabelaCasos.tsx'
import Termo from './Termo.tsx'

const LEITURAS: Record<Origem, string> = {
  ia: 'Resposta lida pela IA',
  regra: 'Andou só por regra',
}

const colunas: Coluna<CasoAtendido>[] = [
  { id: 'codigo', titulo: 'Código', celula: (c) => c.order_id },
  {
    id: 'acao',
    titulo: 'Ação',
    celula: (c) => (
      <>
        {c.acao_rotulo}
        <IndicadorIA analise={c.analise_ia} />
      </>
    ),
  },
  {
    id: 'execucao',
    titulo: 'O que o agente fez',
    celula: (c) => <ExecucaoDoCaso pedido={c.order_id} execucao={c.execucao} />,
  },
  {
    id: 'situacao',
    titulo: (
      <>
        Na simulação
        <Termo id="leituraDoCaso" />
      </>
    ),
    celula: (c) => (
      <>
        {c.situacao_rotulo}
        {/* Em caso encerrado, o passo só repetiria a situação. */}
        {c.estado !== 'encerrado' && c.ultimo_passo_rotulo && (
          <small className="caso-regra">Último passo: {c.ultimo_passo_rotulo}</small>
        )}
        <small className="caso-regra">{LEITURAS[c.leitura]}</small>
      </>
    ),
  },
]

type Props = { consulta: Consulta<CasosAtendidos>; pagina: number; porPagina: number }

/** As exceções que estão com o agente. Só para ver: não há o que decidir aqui. */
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
        <strong>Nada chega de verdade ao cliente, à transportadora ou ao CD:</strong> os envios são simulados ou de
        teste. A coluna “Na simulação” mostra o último dia simulado.
      </p>
      <Consultado consulta={consulta} altura="30rem">
        {({ total, itens, executados_pela_ia: executados, analisados_ia: analisados }) => {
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
          return (
            <div className="pilha">
              {executados !== undefined && (
                <p className="descricao">
                  O agente de IA já enviou <strong>{numero(executados)}</strong> de{' '}
                  {plural(total, 'caso', 'casos')} desta lista.
                </p>
              )}
              <AnalisadosIA analisados={analisados} total={total} />
              <TabelaCasos
                nome="Casos com o agente de IA"
                classe="tabela-atendidos"
                colunas={colunas}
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
