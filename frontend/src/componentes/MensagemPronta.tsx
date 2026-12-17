import { useId, useRef, useState } from 'react'
import type { Investigacao } from '../tipos.ts'

type Mensagem = Investigacao['mensagem']

const DESTINATARIOS: Record<Mensagem['destinatario'], string> = {
  cliente: 'o cliente',
  transportadora: 'a transportadora',
  cd: 'o centro de distribuição',
}

// Guarda as edições enquanto a página está aberta: fechar o pedido não perde o que foi escrito.
const rascunhos = new Map<string, { assunto: string; texto: string }>()

export default function MensagemPronta({ pedido, mensagem }: { pedido: string; mensagem: Mensagem }) {
  const id = useId()
  const campo = useRef<HTMLTextAreaElement>(null)
  const [rascunho, setRascunho] = useState(
    () => rascunhos.get(pedido) ?? { assunto: mensagem.assunto, texto: mensagem.texto },
  )
  const [aviso, setAviso] = useState('')

  function editar(mudanca: Partial<typeof rascunho>) {
    const novo = { ...rascunho, ...mudanca }
    rascunhos.set(pedido, novo)
    setRascunho(novo)
    setAviso('')
  }

  async function copiar() {
    try {
      await navigator.clipboard.writeText(`${rascunho.assunto}\n\n${rascunho.texto}`)
      setAviso('Copiada.')
    } catch {
      campo.current?.select()
      setAviso('O navegador não deixou copiar. O texto está selecionado: use Ctrl+C.')
    }
  }

  return (
    <section>
      <h4>Mensagem para {DESTINATARIOS[mensagem.destinatario] ?? 'enviar'}</h4>
      <p className="descricao">Revise antes de usar. A página não envia nada.</p>
      <label htmlFor={`${id}-assunto`}>Assunto</label>
      <input
        id={`${id}-assunto`}
        value={rascunho.assunto}
        onChange={(e) => editar({ assunto: e.target.value })}
      />
      <label htmlFor={`${id}-texto`}>Texto</label>
      <textarea
        ref={campo}
        id={`${id}-texto`}
        rows={8}
        value={rascunho.texto}
        onChange={(e) => editar({ texto: e.target.value })}
      />
      <div className="acoes">
        <button type="button" className="botao" onClick={copiar}>
          Copiar mensagem
        </button>
        <span role="status">{aviso}</span>
      </div>
    </section>
  )
}
