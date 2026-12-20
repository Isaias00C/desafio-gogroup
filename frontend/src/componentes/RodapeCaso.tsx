import type { DetalheCaso } from '../tipos.ts'
import Decisao from './Decisao.tsx'

/** Aprovar ou recusar, no caso aberto. A resposta fica só neste navegador e nada é executado. */
export default function RodapeCaso({ caso }: { caso: DetalheCaso }) {
  // Sem aprovação a dar, não há botão: o caso é do operador e o rodapé não aparece.
  if (caso.tipo !== 'aprovar') return null
  return (
    <footer className="caso-rodape">
      <div className="caso-acoes">
        <p className="caso-vale">
          Sua resposta vale para: <strong>{caso.acao_rotulo}</strong>
        </p>
        <Decisao codigo={caso.order_id} tipo={caso.tipo} acao={caso.acao} acaoRotulo={caso.acao_rotulo} chave={caso.order_id} />
      </div>
      <small>A resposta fica só neste navegador.</small>
    </footer>
  )
}
