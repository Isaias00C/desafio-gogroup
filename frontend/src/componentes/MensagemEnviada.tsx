import type { DetalheExcecao } from '../tipos.ts'
import { DESTINATARIOS } from './destinatarios.ts'

/** A mensagem que o envio simulado montou. */
export default function MensagemEnviada({ envio }: { envio: NonNullable<DetalheExcecao['envio']> }) {
  return (
    <section className="envio-detalhe">
      <h3>Mensagem enviada {DESTINATARIOS[envio.destinatario]} (simulada)</h3>
      <p className="descricao">Envio automático por regra, com texto pronto. Nenhum e-mail saiu de verdade.</p>
      <p>
        <strong>Assunto:</strong> {envio.assunto}
      </p>
      <p className="texto-ia">{envio.texto}</p>
    </section>
  )
}
