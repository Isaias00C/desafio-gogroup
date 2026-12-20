import { useRef } from 'react'
import { registrar, useAprovacoes } from '../aprovacoes.ts'
import { dataHora, numero } from '../formato.ts'
import TabelaCasos, { type Coluna } from './TabelaCasos.tsx'

const SIMULACAO = 'simulacao:'

type Aprovado = { chave: string; codigo: string; decisao: string; rotulo?: string; quando?: string }

/** O que o operador aprovou. Fica só neste navegador e nada é executado. */
export default function AprovadosPorVoce() {
  const registros = useAprovacoes()
  const secao = useRef<HTMLElement>(null)
  const aprovados: Aprovado[] = Object.entries(registros)
    .filter(([, r]) => r.situacao === 'aprovada')
    .map(([chave, r]) => ({ ...r, chave, codigo: chave.replace(SIMULACAO, '') }))
    .sort((a, b) => (b.quando ?? '').localeCompare(a.quando ?? ''))

  const colunas: Coluna<Aprovado>[] = [
    { id: 'codigo', titulo: 'Código', celula: (a) => a.codigo },
    {
      id: 'acao',
      titulo: 'Ação aprovada',
      celula: (a) => (
        <>
          {a.rotulo ?? a.decisao.replaceAll('_', ' ')}
          {a.chave.startsWith(SIMULACAO) && <small className="caso-regra">Caso da simulação</small>}
        </>
      ),
    },
    { id: 'situacao', titulo: 'Aprovado em', celula: (a) => (a.quando ? dataHora(a.quando) : '—') },
    {
      id: 'decisao',
      titulo: 'Decisão',
      celula: (a) => (
        <button
          type="button"
          className="botao"
          onClick={() => {
            registrar(a.chave, a.decisao, null)
            // A linha some com o botão: o foco fica na seção.
            secao.current?.focus({ preventScroll: true })
          }}
        >
          Desfazer<span className="so-leitor"> {a.codigo}</span>
        </button>
      ),
    },
  ]

  return (
    <section className="pilha secao-agente" aria-labelledby="titulo-aprovados" ref={secao} tabIndex={-1}>
      <h3 id="titulo-aprovados">Aprovados por você ({numero(aprovados.length)})</h3>
      <p className="nota">A aprovação fica só neste navegador. O envio é simulado: nada é executado.</p>
      {aprovados.length === 0 ? (
        <p className="aviso">Você ainda não aprovou nenhum caso.</p>
      ) : (
        <TabelaCasos nome="Casos aprovados por você" colunas={colunas} itens={aprovados} chave={(a) => a.chave} />
      )}
    </section>
  )
}
