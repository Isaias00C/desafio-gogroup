import { dinheiro } from '../formato.ts'
import type { DetalheCaso } from '../tipos.ts'

const CONFIANCA = { alta: 'alta', media: 'média', baixa: 'baixa' } as const

/** Quem marca a opção: a decisão da regra, a sugestão da IA, ou as duas. */
function marca(opcao: DetalheCaso['opcoes'][number], sugestao: DetalheCaso['sugestao']) {
  const daIa = sugestao.origem === 'ia' && opcao.acao === sugestao.acao
  if (opcao.escolhida && daIa) return 'Escolhida pela regra e pela IA'
  if (opcao.escolhida) return sugestao.origem === 'ia' ? 'Decisão da regra' : 'Escolhida'
  return daIa ? 'Sugestão da IA' : null
}

/** A coluna da direita do popup: o que o agente sugere e por quê. */
export default function SugestaoAgente({ caso }: { caso: DetalheCaso }) {
  const { sugestao, opcoes } = caso
  const diverge = sugestao.acao !== caso.acao
  const revisao = sugestao.revisao_ia
  return (
    <section className="caso-sugestao" aria-labelledby="caso-titulo-sugestao">
      <div className="caso-sugestao-topo">
        <h3 id="caso-titulo-sugestao">O agente sugere: {sugestao.acao_rotulo}</h3>
        <span className={sugestao.origem === 'ia' ? 'etiqueta etiqueta-ia' : 'etiqueta etiqueta-neutra'}>
          {sugestao.origem === 'ia' ? 'Sugestão da IA' : 'Sugestão da regra'}
        </span>
      </div>
      {diverge && (
        <p className="caso-diverge">
          <strong>A sugestão é outra ação.</strong> A regra decidiu {caso.acao_rotulo}; a IA sugere{' '}
          {sugestao.acao_rotulo}.
        </p>
      )}
      <p>{sugestao.justificativa}</p>

      <div>
        <h4 id="caso-titulo-opcoes">Comparação das opções</h4>
        <ul className="opcoes" aria-labelledby="caso-titulo-opcoes">
          {opcoes.map((o) => {
            const marcada = marca(o, sugestao)
            return (
              <li key={o.acao} className={marcada ? 'opcao opcao-marcada' : 'opcao'}>
                <div className="opcao-nome">
                  <strong>{o.rotulo}</strong>
                  {marcada && <span className="etiqueta etiqueta-ia">✓ {marcada}</span>}
                </div>
                <dl className="opcao-valores">
                  <div>
                    <dt>Custo</dt>
                    <dd>{dinheiro(o.custo)}</dd>
                  </div>
                  <div>
                    <dt>Valor recuperável</dt>
                    <dd>{dinheiro(o.valor_recuperavel)}</dd>
                  </div>
                </dl>
              </li>
            )
          })}
        </ul>
        <small>O valor recuperável é o que a ação evita perder, já descontado o custo dela. Pode ficar negativo.</small>
      </div>

      {sugestao.mensagem && (
        <div className="caso-mensagem">
          <h4>Mensagem pronta para o cliente</h4>
          <p>
            <strong>Assunto:</strong> {sugestao.mensagem.assunto}
          </p>
          <p className="caso-mensagem-texto">{sugestao.mensagem.texto}</p>
          <small>Rascunho: nada é enviado de verdade.</small>
        </div>
      )}

      <p className="caso-revisao">
        <strong>Revisão da IA:</strong>{' '}
        {revisao
          ? `${revisao.concorda ? 'concorda' : 'discorda'} (confiança ${CONFIANCA[revisao.confianca]})`
          : 'ainda não foi revisada.'}
      </p>
    </section>
  )
}
