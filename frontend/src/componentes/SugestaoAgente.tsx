import { dinheiro } from '../formato.ts'
import type { DetalheCaso } from '../tipos.ts'

const CONFIANCA = { alta: 'alta', media: 'média', baixa: 'baixa' } as const

/** Quem marca a opção: a decisão da regra, a sugestão da IA, ou as duas. */
function marca(opcao: DetalheCaso['opcoes'][number], { sugestao, analise_ia: analise }: DetalheCaso) {
  // A IA discordou da regra e a ação dela é a que vale.
  if (opcao.escolhida && analise?.concorda_com_regra === false && analise.acao === opcao.acao) return 'Decisão da IA'
  // No caso que o agente não atendeu, ninguém sugere a ação: ela é a que a regra indicava.
  if (sugestao.passou_para_pessoa) return opcao.escolhida ? 'Indicada pela regra' : null
  const daIa = sugestao.origem === 'ia' && opcao.acao === sugestao.acao
  if (opcao.escolhida && daIa) return 'Escolhida pela regra e pela IA'
  if (opcao.escolhida) return sugestao.origem === 'ia' ? 'Decisão da regra' : 'Escolhida'
  return daIa ? 'Sugestão da IA' : null
}

/** O título da coluna e a etiqueta de quem decidiu. */
function cabecalho({ origem, acao_rotulo, passou_para_pessoa: passou }: DetalheCaso['sugestao']) {
  if (origem === 'ia') {
    return passou
      ? { titulo: 'A IA passou este caso para você', etiqueta: 'Decisão da IA' }
      : { titulo: `A IA sugere: ${acao_rotulo}`, etiqueta: 'Sugestão da IA' }
  }
  return passou
    ? { titulo: 'O e-mail da IA foi barrado pela conferência', etiqueta: 'Conferência do código' }
    : { titulo: `A regra indica: ${acao_rotulo}`, etiqueta: 'Sugestão da regra' }
}

/** A coluna da direita do caso aberto: o que a regra ou a IA indica e por quê. */
export default function SugestaoAgente({ caso }: { caso: DetalheCaso }) {
  const { sugestao, opcoes } = caso
  const passou = sugestao.passou_para_pessoa
  const diverge = !passou && sugestao.acao !== caso.acao
  const revisao = sugestao.revisao_ia
  // Caso analisado: a sugestão é a própria decisão da IA, com justificativa e mensagem já no bloco da análise.
  const daAnalise = sugestao.origem === 'ia' && !!caso.analise_ia
  const { titulo, etiqueta } = daAnalise
    ? { titulo: `A IA escolheu: ${sugestao.acao_rotulo}`, etiqueta: 'Decisão da IA' }
    : cabecalho(sugestao)
  return (
    <section className="caso-sugestao" aria-labelledby="caso-titulo-sugestao">
      <div className="caso-sugestao-topo">
        <h3 id="caso-titulo-sugestao">{titulo}</h3>
        <span className={sugestao.origem === 'ia' ? 'etiqueta etiqueta-ia' : 'etiqueta etiqueta-neutra'}>
          {etiqueta}
        </span>
      </div>
      {passou && (
        <p>
          A regra indicava: <strong>{caso.acao_rotulo}</strong>. Nada foi enviado.
        </p>
      )}
      {diverge && (
        <p className="caso-diverge">
          <strong>A sugestão é outra ação.</strong> A ação do caso é {caso.acao_rotulo}; esta sugestão é{' '}
          {sugestao.acao_rotulo}.
        </p>
      )}
      {!daAnalise && (
        <p>
          {passou && <strong>Motivo: </strong>}
          {sugestao.justificativa}
        </p>
      )}

      <div>
        <h4 id="caso-titulo-opcoes">Comparação das opções</h4>
        <ul className="opcoes" aria-labelledby="caso-titulo-opcoes">
          {opcoes.map((o) => {
            const marcada = marca(o, caso)
            return (
              <li key={o.acao} className={marcada ? 'opcao opcao-marcada' : 'opcao'}>
                <div className="opcao-nome">
                  <strong>{o.rotulo}</strong>
                  {marcada && (
                    <span className={passou ? 'etiqueta etiqueta-neutra' : 'etiqueta etiqueta-ia'}>✓ {marcada}</span>
                  )}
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

      {sugestao.mensagem && !daAnalise && (
        <div className="caso-mensagem">
          <h4>{passou ? 'Rascunho da investigação da IA' : 'Mensagem pronta'}</h4>
          <p>
            <strong>Assunto:</strong> {sugestao.mensagem.assunto}
          </p>
          <p className="caso-mensagem-texto">{sugestao.mensagem.texto}</p>
          <small>Rascunho: nada é enviado por esta tela.</small>
        </div>
      )}

      {/* No caso devolvido ou já analisado, "ainda não foi revisada" contradiria o resto do caso. */}
      {(revisao || (!passou && caso.analise_ia === undefined)) && (
        <p className="caso-revisao">
          <strong>Revisão da IA:</strong>{' '}
          {revisao
            ? `${revisao.concorda ? 'concorda' : 'discorda'} (confiança ${CONFIANCA[revisao.confianca]})`
            : 'ainda não foi revisada.'}
        </p>
      )}
    </section>
  )
}
