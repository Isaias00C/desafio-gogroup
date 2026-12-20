import { dataHora } from '../formato.ts'
import type { Execucao } from '../tipos.ts'

const PARA = { cliente: 'ao cliente', transportadora: 'à transportadora', cd: 'ao CD' }
const ENVIO = { simulado: ' (simulado)', teste: ' (envio de teste)' }

/** O que o agente de IA fez no caso. Sem execução registrada, o caso ainda está na fila dele. */
export default function ExecucaoDoCaso({ pedido, execucao }: { pedido: string; execucao?: Execucao | null }) {
  if (!execucao) return <span className="etiqueta etiqueta-neutra">Na fila do agente</span>

  const { resultado, feito_em, envio, destinatario, assunto, texto, motivo } = execucao
  const quando = feito_em && <small>{dataHora(feito_em)}</small>

  if (resultado === 'passou_para_pessoa') {
    return (
      <div className="execucao">
        <span className="etiqueta etiqueta-atencao etiqueta-quebra">O agente passou para uma pessoa</span>
        {motivo && <span>{motivo}</span>}
        {quando}
      </div>
    )
  }

  return (
    <div className="execucao">
      <span className="etiqueta etiqueta-ia etiqueta-quebra">
        {destinatario ? `E-mail enviado ${PARA[destinatario]}` : 'Feito pelo agente de IA'}
        {envio && ENVIO[envio]}
      </span>
      {quando}
      {(assunto || texto) && (
        <details>
          <summary>
            Ver e-mail<span className="so-leitor"> do caso {pedido}</span>
          </summary>
          <div className="execucao-mensagem">
            {assunto && (
              <p>
                <strong>Assunto:</strong> {assunto}
              </p>
            )}
            {texto && <p className="caso-mensagem-texto">{texto}</p>}
          </div>
        </details>
      )}
    </div>
  )
}
