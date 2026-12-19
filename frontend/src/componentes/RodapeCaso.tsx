import type { DetalheCaso } from '../tipos.ts'
import Decisao from './Decisao.tsx'

/** Os botões do popup. A resposta fica só neste navegador e nada é executado. */
export default function RodapeCaso({ caso }: { caso: DetalheCaso }) {
  const assumir = caso.tipo === 'assumir'
  return (
    <footer className="caso-rodape">
      <div className="caso-acoes">
        {!assumir && (
          <p className="caso-vale">
            Sua resposta vale para: <strong>{caso.acao_rotulo}</strong>
          </p>
        )}
        <Decisao
          codigo={caso.order_id}
          tipo={caso.tipo}
          acao={caso.acao}
          chave={caso.order_id}
          textoAssumir={caso.sugestao.mensagem ? 'Assumir e avisar o cliente' : 'Assumir o caso'}
        />
        {assumir && (
          <span className="caso-em-breve">
            <button type="button" className="botao" disabled aria-describedby="caso-em-breve">
              Escolher outra ação
            </button>
            <small id="caso-em-breve">Em breve</small>
          </span>
        )}
      </div>
      <small>A resposta fica só neste navegador.</small>
    </footer>
  )
}
