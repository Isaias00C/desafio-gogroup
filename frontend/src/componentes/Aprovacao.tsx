import { registrar, useAprovacao } from '../aprovacoes.ts'

type Props = { pedido: string; decisao: string; requerAprovacao: boolean }

export default function Aprovacao({ pedido, decisao, requerAprovacao }: Props) {
  const situacao = useAprovacao(pedido, decisao)

  if (!requerAprovacao) return <p className="descricao">Esta decisão pode seguir sem aprovação.</p>
  return (
    <div className="aprovacao">
      <div className="acoes" role="status">
        {situacao ? (
          <>
            <strong>{situacao === 'aprovada' ? '✓ Você aprovou' : '✕ Você recusou'}</strong>
            <button type="button" className="botao" onClick={() => registrar(pedido, decisao, null)}>
              Desfazer
            </button>
          </>
        ) : (
          <>
            <button
              type="button"
              className="botao botao-principal"
              onClick={() => registrar(pedido, decisao, 'aprovada')}
            >
              Aprovar decisão
            </button>
            <button type="button" className="botao" onClick={() => registrar(pedido, decisao, 'recusada')}>
              Recusar
            </button>
          </>
        )}
      </div>
      <p className="descricao">
        Demonstração: fica guardado só neste navegador. Nada é enviado nem executado.
      </p>
    </div>
  )
}
