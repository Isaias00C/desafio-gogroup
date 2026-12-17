import { useEffect, useState } from 'react'
import { dataHora, dinheiro, numero } from '../formato.ts'
import type { Investigacao, Opcao } from '../tipos.ts'
import MensagemPronta from './MensagemPronta.tsx'

const CONFIANCA: Record<Investigacao['confianca'], string> = { alta: 'alta', media: 'média', baixa: 'baixa' }

type Props = {
  /** Momento em que o agente começou. Só existe enquanto ele trabalha. */
  inicio?: number
  erro?: string
  investigacao: Investigacao | null
  opcoes: Opcao[]
  rotuloDecisao: (codigo: string) => string
  iniciar: () => void
}

export default function AgenteIA({ inicio, erro, investigacao, opcoes, rotuloDecisao, iniciar }: Props) {
  if (investigacao) {
    return <Resultado inv={investigacao} opcoes={opcoes} rotuloDecisao={rotuloDecisao} />
  }
  return (
    <section className="agente">
      <h3>Agente de IA</h3>
      <p>
        O agente consulta os dados deste pedido, escolhe entre as opções possíveis e escreve a mensagem.
      </p>
      <div className="acoes">
        <button
          type="button"
          className="botao botao-principal"
          disabled={inicio !== undefined}
          onClick={iniciar}
        >
          {inicio !== undefined ? 'Investigando…' : erro ? 'Tentar de novo' : 'Investigar com IA'}
        </button>
        {inicio !== undefined && <Cronometro inicio={inicio} />}
      </div>
      <div role="status">
        {inicio !== undefined && (
          <p className="descricao">Aguardando a resposta do agente. Pode demorar vários segundos.</p>
        )}
      </div>
      {erro && (
        <p role="alert">
          <strong className="texto-erro">A investigação não foi feita.</strong> {erro} A recomendação por regra continua
          valendo.
        </p>
      )}
    </section>
  )
}

function Cronometro({ inicio }: { inicio: number }) {
  const [agora, setAgora] = useState(Date.now)
  useEffect(() => {
    const relogio = setInterval(() => setAgora(Date.now()), 1000)
    return () => clearInterval(relogio)
  }, [])
  return <span aria-hidden="true">{numero(Math.max(0, Math.floor((agora - inicio) / 1000)))} s</span>
}

type ResultadoProps = { inv: Investigacao; opcoes: Opcao[]; rotuloDecisao: (codigo: string) => string }

function Resultado({ inv, opcoes, rotuloDecisao }: ResultadoProps) {
  const daRegra = opcoes.find((o) => o.codigo === inv.decisao_regra)
  return (
    <section className="agente">
      <h3>Investigação da IA</h3>
      {inv.concorda_com_regra ? (
        <p>
          <strong>Concorda com a regra:</strong> {inv.rotulo}.
        </p>
      ) : (
        <div className="discordancia">
          <p>
            <strong>A IA discorda da regra.</strong> Compare antes de decidir.
          </p>
          <dl>
            <div>
              <dt>IA</dt>
              <dd>
                <strong>{inv.rotulo}</strong>
                <span>Custa {dinheiro(inv.custo)}</span>
                <span>Recuperável: {dinheiro(inv.valor_recuperavel)}</span>
              </dd>
            </div>
            <div>
              <dt>Regra</dt>
              <dd>
                <strong>{daRegra?.rotulo ?? rotuloDecisao(inv.decisao_regra)}</strong>
                {daRegra && (
                  <>
                    <span>Custa {dinheiro(daRegra.custo)}</span>
                    <span>Recuperável: {dinheiro(daRegra.valor_recuperavel)}</span>
                  </>
                )}
              </dd>
            </div>
          </dl>
        </div>
      )}
      <p>
        <strong>Confiança {CONFIANCA[inv.confianca] ?? inv.confianca}</strong>, segundo o próprio modelo.
      </p>

      <section>
        <h4>O que aconteceu</h4>
        <p className="texto-ia">{inv.diagnostico}</p>
      </section>
      {inv.evidencias.length > 0 && (
        <section>
          <h4>Evidências</h4>
          <ul className="lista">
            {inv.evidencias.map((texto, i) => (
              <li key={i}>{texto}</li>
            ))}
          </ul>
        </section>
      )}
      <MensagemPronta pedido={inv.order_id} mensagem={inv.mensagem} />

      {inv.passos.length > 0 && (
        <details>
          <summary>Passos do agente ({numero(inv.passos.length)})</summary>
          <ol className="lista">
            {inv.passos.map((passo, i) => (
              <li key={i}>{passo.resumo}</li>
            ))}
          </ol>
        </details>
      )}
      <p className="descricao">
        Modelo {inv.modelo}, em {dataHora(inv.gerado_em)}. Custo e valor saem do nosso cálculo, não da IA.
      </p>
    </section>
  )
}
