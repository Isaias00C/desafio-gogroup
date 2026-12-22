import { useEffect, useRef, useState } from 'react'
import { numero, numeroDecimal } from '../formato.ts'
import type { AnaliseIA as Analise, EventoAoVivo, ResultadoAoVivo } from '../tipos.ts'
import AnaliseIA from './AnaliseIA.tsx'

const ERRO = 'Não foi possível falar com o servidor. Verifique a conexão e tente de novo.'

type Estado = { fase: 'parada' | 'rodando' | 'pronta' | 'erro'; passos: string[]; erro?: string; resultado?: ResultadoAoVivo }

/** Lê a resposta enquanto ela chega: uma linha JSON por acontecimento. */
async function acompanhar(pedido: string, sinal: AbortSignal, receber: (evento: EventoAoVivo) => void) {
  const resposta = await fetch(`/api/pendencias/${encodeURIComponent(pedido)}/analise`, { method: 'POST', signal: sinal })
  if (!resposta.ok || !resposta.body) {
    const corpo = await resposta.json().catch(() => null)
    receber({ evento: 'erro', texto: typeof corpo?.detail === 'string' ? corpo.detail : ERRO })
    return
  }
  const leitor = resposta.body.pipeThrough(new TextDecoderStream()).getReader()
  let resto = ''
  for (;;) {
    const { done, value } = await leitor.read()
    if (done) break
    const linhas = (resto + value).split('\n')
    resto = linhas.pop() ?? ''
    for (const linha of linhas) if (linha) receber(JSON.parse(linha) as EventoAoVivo)
  }
}

type Props = {
  pedido: string
  /** A decisão que vale na fila, para comparar. */
  emVigor: Analise | null | undefined
}

/** O agente analisando este caso na hora, passo a passo. O resultado não é gravado nem muda a fila. */
export default function AnaliseAoVivo({ pedido, emVigor }: Props) {
  const [estado, setEstado] = useState<Estado>({ fase: 'parada', passos: [] })
  const controle = useRef<AbortController>(undefined)

  useEffect(() => () => controle.current?.abort(), [])

  async function analisar() {
    const atual = new AbortController()
    controle.current = atual
    setEstado({ fase: 'rodando', passos: [] })
    const receber = (evento: EventoAoVivo) => {
      if (atual.signal.aborted) return
      setEstado((antes) => {
        if (evento.evento === 'passo') return { ...antes, passos: [...antes.passos, evento.texto] }
        if (evento.evento === 'erro') return { ...antes, fase: 'erro', erro: evento.texto }
        return { ...antes, fase: 'pronta', resultado: evento }
      })
    }
    try {
      await acompanhar(pedido, atual.signal, receber)
    } catch {
      receber({ evento: 'erro', texto: ERRO })
    }
    // A conexão que cai no meio termina sem resultado e sem erro.
    if (!atual.signal.aborted) setEstado((antes) => (antes.fase === 'rodando' ? { ...antes, fase: 'erro', erro: ERRO } : antes))
  }

  const { fase, passos, erro, resultado } = estado
  return (
    <section className="ao-vivo" aria-labelledby="titulo-ao-vivo">
      <div className="ao-vivo-topo">
        <div>
          <h3 id="titulo-ao-vivo">Ver o agente trabalhando</h3>
          <small>Ele analisa este caso agora, do zero. O resultado aparece só aqui: não muda a fila.</small>
        </div>
        <button type="button" className="botao botao-principal" onClick={analisar} disabled={fase === 'rodando'}>
          {fase === 'rodando' ? 'Analisando…' : fase === 'parada' ? 'Analisar este caso agora' : 'Analisar de novo'}
        </button>
      </div>
      <div role="status">
        {passos.length > 0 && (
          <ol className="ao-vivo-passos">
            {passos.map((passo, i) => (
              <li key={i}>{passo}</li>
            ))}
          </ol>
        )}
        {fase === 'rodando' && (
          <p>
            <span className="analisando" aria-hidden="true">
              <span className="analisando-circulo" />
            </span>{' '}
            A IA está pensando…
          </p>
        )}
      </div>
      {fase === 'erro' && (
        <p className="caso-diverge" role="alert">
          {erro}
        </p>
      )}
      {resultado && (
        <>
          <AnaliseIA analise={resultado.analise} idTitulo="titulo-resultado-ao-vivo" />
          <p>
            {comparar(resultado, emVigor)}{' '}
            <small>
              Levou {numeroDecimal(resultado.segundos)} segundos e {numero(resultado.tokens)} tokens
              {resultado.custo_usd > 0 && `, ou US$ ${resultado.custo_usd.toLocaleString('pt-BR', { maximumFractionDigits: 4 })}`}.
            </small>
          </p>
        </>
      )}
    </section>
  )
}

function comparar({ mesma_acao: mesma }: ResultadoAoVivo, emVigor: Props['emVigor']) {
  if (mesma === null) return 'O código recusou as duas respostas da IA, e por isso o caso iria para uma pessoa.'
  if (!emVigor?.acao_rotulo) return 'Este caso ainda não tinha uma decisão da IA.'
  return mesma
    ? 'É a mesma ação da decisão em vigor.'
    : `É outra ação: a decisão em vigor, que continua valendo, é ${emVigor.acao_rotulo}.`
}
