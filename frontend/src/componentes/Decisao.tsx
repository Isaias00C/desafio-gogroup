import { useEffect, useRef } from 'react'
import { RESPOSTAS, registrar, useAprovacoes, type Situacao } from '../aprovacoes.ts'
import type { TipoPendencia } from '../tipos.ts'

type Props = {
  codigo: string
  tipo: TipoPendencia
  acao: string
  acaoRotulo: string
  /** Onde a resposta fica guardada. Os casos simulados usam uma chave própria. */
  chave: string
}

/** O que fazer num caso. Aprovar e recusar ficam só neste navegador; os demais são do operador, sem escolha. */
export default function Decisao({ codigo, tipo, acao, acaoRotulo, chave }: Props) {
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

  if (tipo === 'assumir') return <span className="para-tratar">Para você tratar</span>

  function responder(situacao: Situacao | null) {
    respondeuAqui.current = true
    registrar(chave, acao, situacao, acaoRotulo)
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
