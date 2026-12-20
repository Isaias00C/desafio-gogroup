import { dataHora, dinheiro, numero } from '../formato.ts'
import type { AnaliseIA as Analise, Trava } from '../tipos.ts'
import IndicadorIA from './IndicadorIA.tsx'

const CONFIANCA = { alta: 'alta', media: 'média', baixa: 'baixa' } as const
const PROVEDORES: Record<string, string> = { groq: 'Groq', anthropic: 'Anthropic' }
const PARA: Record<string, string> = { cliente: 'o cliente', transportadora: 'a transportadora', cd: 'o CD' }

/** O nome do que cada trava mediu e do limite. Trava fora daqui mostra só a frase dela. */
const MEDIDAS: Record<string, { valor: string; limite?: string; formatar: (n: number) => string }> = {
  risco_alto: { valor: 'Valor em risco', limite: 'Limite', formatar: dinheiro },
  reembolso_acima_do_limite: { valor: 'Reembolso', limite: 'Limite', formatar: dinheiro },
  acima_do_limite: { valor: 'Custo da ação', limite: 'Limite', formatar: dinheiro },
  teto_do_dia: { valor: 'Gasto do dia com esta ação', limite: 'Teto', formatar: dinheiro },
  cliente_com_varias_excecoes: { valor: 'Exceções abertas do cliente', limite: 'Barra a partir de', formatar: numero },
  custa_mais: { valor: 'Valor recuperável', formatar: dinheiro },
  atraso_longo_sem_valor: { valor: 'Valor recuperável', formatar: dinheiro },
}

function medida({ codigo, valor, limite }: Trava) {
  const nomes = MEDIDAS[codigo]
  if (!nomes || valor === null) return null
  const texto = `${nomes.valor}: ${nomes.formatar(valor)}`
  return nomes.limite && limite !== null ? `${texto}. ${nomes.limite}: ${nomes.formatar(limite)}` : texto
}

type Props = { analise: Analise | null }

/** A análise da IA no caso aberto: o que o código barrou, o que ela recomenda e por quê. Nada chega a ninguém. */
export default function AnaliseIA({ analise }: Props) {
  return (
    <section className="caso-sugestao caso-analise" aria-labelledby="caso-titulo-analise">
      <div className="caso-sugestao-topo">
        <h3 id="caso-titulo-analise">
          {analise?.acao_rotulo
            ? `${analise.situacao === 'passou' ? 'Decisão' : 'Recomendação'} do Agente: ${analise.acao_rotulo}`
            : 'Análise do Agente'}
        </h3>
        <IndicadorIA analise={analise} />
      </div>
      {analise ? (
        <Conteudo analise={analise} />
      ) : (
        <p>Este caso aguarda o agente.</p>
      )}
    </section>
  )
}

function Conteudo({ analise }: { analise: Analise }) {
  const { diagnostico, justificativa, confianca, travas, mensagem, provedor, modelo } = analise
  return (
    <>
      {analise.situacao === 'passou' && <p>Nenhuma trava barrou este caso. Os envios são simulados: nada chega a ninguém.</p>}
      {travas.length > 0 && (
        <div className="caso-motivo">
          <h4>O que barrou (travas do código)</h4>
          <ul>
            {travas.map((trava) => (
              <li key={trava.codigo}>
                {trava.rotulo}
                {medida(trava) && <small>{medida(trava)}</small>}
              </li>
            ))}
          </ul>
        </div>
      )}
      {analise.concorda_com_regra === false && (
        <p className="caso-diverge">
          <strong>É diferente da regra</strong>
          , que indica {analise.acao_regra_rotulo}.
        </p>
      )}
      {diagnostico && (
        <div>
          <h4>Diagnóstico</h4>
          <p>{diagnostico}</p>
        </div>
      )}
      {justificativa && (
        <div>
          <h4>Justificativa</h4>
          <p>{justificativa}</p>
        </div>
      )}
      {mensagem && (
        <details className="recolhido">
          <summary>Ver a mensagem para {PARA[mensagem.destinatario] ?? 'o destinatário'}</summary>
          <div className="caso-mensagem">
            <p>
              <strong>Assunto:</strong> {mensagem.assunto}
            </p>
            <p className="caso-mensagem-texto">{mensagem.texto}</p>
            <small>
              Escrita pela IA. {analise.situacao === 'passou' ? 'O envio é só simulado.' : 'Não foi enviada.'}
            </small>
          </div>
        </details>
      )}
      <p className="caso-revisao">
        <small>
          {confianca && `Confiança declarada pela IA: ${CONFIANCA[confianca]}. `}
          Os valores são calculados pelo código, não pela IA. Analisado em {dataHora(analise.feito_em)}
          {modelo && ` com o modelo ${modelo}`}
          {provedor && ` (${PROVEDORES[provedor] ?? provedor})`}.
        </small>
      </p>
    </>
  )
}
