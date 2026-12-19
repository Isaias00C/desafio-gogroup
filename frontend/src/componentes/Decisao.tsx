import { useEffect, useRef } from 'react'
import { registrar, useAprovacoes, type Situacao } from '../aprovacoes.ts'
import type { TipoPendencia } from '../tipos.ts'

const RESPOSTAS: Record<Situacao, string> = {
  aprovada: '✓ Você aprovou',
  recusada: '✕ Você recusou',
  assumida: '✓ Você assumiu',
}

type Props = {
  codigo: string
  tipo: TipoPendencia
  acao: string
  /** Onde a resposta fica guardada. Os casos simulados usam uma chave própria. */
  chave: string
  /** Texto do botão de assumir. Sem ele, um caso de assumir só diz "Para você assumir". */
  textoAssumir?: string
}

/** A célula "Decisão" de um caso. Aprovar e recusar, ou assumir, ficam só neste navegador. */
export default function Decisao({ codigo, tipo, acao, chave, textoAssumir }: Props) {
  const registro = useAprovacoes()[chave]
  const resposta = registro?.decisao === acao ? registro.situacao : undefined
  const area = useRef<HTMLDivElement>(null)
  const respondeuAqui = useRef(false)

  // O botão clicado some: o foco vai para o que entrou no lugar dele, e não para o começo da página.
  useEffect(() => {
    if (!respondeuAqui.current) return
    respondeuAqui.current = false
    area.current?.querySelector('button')?.focus()
  }, [resposta])

  if (tipo === 'assumir' && !resposta && !textoAssumir) return <span className="para-assumir">Para você assumir</span>

  function responder(situacao: Situacao | null) {
    respondeuAqui.current = true
    registrar(chave, acao, situacao)
  }

  return (
    <div className="decisao" role="status" ref={area}>
      {resposta ? (
        <>
          <strong>{RESPOSTAS[resposta]}</strong>
          <button type="button" className="botao" onClick={() => responder(null)}>
            Desfazer<span className="so-leitor"> {codigo}</span>
          </button>
        </>
      ) : tipo === 'assumir' ? (
        <button type="button" className="botao botao-principal" onClick={() => responder('assumida')}>
          {textoAssumir}
          <span className="so-leitor"> {codigo}</span>
        </button>
      ) : (
        <>
          <button type="button" className="botao botao-principal" onClick={() => responder('aprovada')}>
            Aprovar<span className="so-leitor"> {codigo}</span>
          </button>
          <button type="button" className="botao" onClick={() => responder('recusada')}>
            Recusar<span className="so-leitor"> {codigo}</span>
          </button>
        </>
      )}
    </div>
  )
}
