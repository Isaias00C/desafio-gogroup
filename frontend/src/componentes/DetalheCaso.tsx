import { useEffect, useRef, type KeyboardEvent } from 'react'
import { useApi } from '../api.ts'
import { fecharCaso } from '../caso.ts'
import { numero } from '../formato.ts'
import type { DetalheCaso as Dados } from '../tipos.ts'
import { useParametros } from '../url.ts'
import CasoDados from './CasoDados.tsx'
import Consultado from './Consultado.tsx'
import RodapeCaso from './RodapeCaso.tsx'
import SugestaoAgente from './SugestaoAgente.tsx'

const FOCAVEIS = 'button:not(:disabled), a[href], input, select, textarea, [tabindex]:not([tabindex="-1"])'

/** Do último botão o Tab volta ao primeiro, e do primeiro o Shift+Tab vai ao último, em vez de sair da janela. */
function prenderOTab(e: KeyboardEvent<HTMLDialogElement>) {
  if (e.key !== 'Tab') return
  const focaveis = [...e.currentTarget.querySelectorAll<HTMLElement>(FOCAVEIS)]
  const primeiro = focaveis[0]
  const ultimo = focaveis[focaveis.length - 1]
  if (!primeiro || !ultimo) return
  const atual = document.activeElement
  if (e.shiftKey && (atual === primeiro || !focaveis.includes(atual as HTMLElement))) {
    e.preventDefault()
    ultimo.focus()
  } else if (!e.shiftKey && atual === ultimo) {
    e.preventDefault()
    primeiro.focus()
  }
}

/** O popup do caso que está em `?caso=` na URL. Sem o parâmetro, não mostra nada. */
export default function DetalheCaso() {
  const pedido = useParametros().get('caso')
  // A chave faz cada caso começar do zero, sem mostrar os dados do anterior.
  return pedido ? <Janela key={pedido} pedido={pedido} /> : null
}

function Janela({ pedido }: { pedido: string }) {
  const janela = useRef<HTMLDialogElement>(null)
  const titulo = useRef<HTMLHeadingElement>(null)
  // Onde o botão do mouse desceu: só fecha clicando fora se foi fora desde o começo.
  const desceu = useRef<EventTarget | null>(null)
  // Buscado só quando o popup abre.
  const consulta = useApi<Dados>(`/api/pendencias/${encodeURIComponent(pedido)}`)
  const caso = consulta.dados

  useEffect(() => {
    const dialogo = janela.current
    if (dialogo && !dialogo.open) dialogo.showModal()
    titulo.current?.focus()
    // O foco volta ao botão do código que abriu o popup, se ele estiver na página.
    return () => document.querySelector<HTMLElement>(`[data-caso="${CSS.escape(pedido)}"]`)?.focus()
  }, [pedido])

  return (
    // O elemento dialog já é modal e prende o Tab e o Esc; os atributos deixam isso explícito.
    <dialog
      ref={janela}
      className="caso-janela"
      role="dialog"
      aria-modal="true"
      aria-labelledby="titulo-caso"
      onClose={fecharCaso}
      onKeyDown={prenderOTab}
      onMouseDown={(e) => {
        desceu.current = e.target
      }}
      onClick={(e) => e.target === e.currentTarget && desceu.current === e.target && janela.current?.close()}
    >
      <header className="caso-topo">
        <div className="caso-identificacao">
          <div className="caso-linha">
            <h2 id="titulo-caso" ref={titulo} tabIndex={-1}>
              <span className="so-leitor">Caso </span>
              {pedido}
            </h2>
            {caso && (
              <span className={caso.tipo === 'aprovar' ? 'etiqueta etiqueta-atencao' : 'etiqueta etiqueta-neutra'}>
                {caso.tipo === 'aprovar' ? 'Precisa da sua aprovação' : 'Para você assumir'}
              </span>
            )}
          </div>
          {caso && <Apoio caso={caso} />}
        </div>
        <button type="button" className="botao caso-fechar" aria-label="Fechar" onClick={() => janela.current?.close()}>
          <span aria-hidden="true">×</span>
        </button>
      </header>
      {consulta.status === 404 ? (
        <div className="aviso" role="alert">
          <p>
            <strong>Esse caso saiu da lista de hoje.</strong>
          </p>
          <button type="button" className="botao" onClick={() => janela.current?.close()}>
            Voltar à lista
          </button>
        </div>
      ) : (
        <Consultado consulta={consulta} altura="18rem">
          {(dados) => (
            <>
              <div className="caso-corpo">
                <CasoDados caso={dados} />
                <SugestaoAgente caso={dados} />
              </div>
              <RodapeCaso caso={dados} />
            </>
          )}
        </Consultado>
      )}
    </dialog>
  )
}

function Apoio({ caso }: { caso: Dados }) {
  const { excecao } = caso
  const partes = [excecao.tipo_rotulo, excecao.status_rotulo, `${numero(caso.posicao)}º na fila`]
  return (
    <p className="caso-apoio">
      {partes.join(' · ')}
      {caso.reserva_atraso && (
        <>
          {' · '}
          <span className="etiqueta etiqueta-reserva">Atraso longo</span>
        </>
      )}
      {caso.outra_impressora && (
        <>
          {' · '}
          <span className="etiqueta etiqueta-neutra">Em outra impressora</span>
        </>
      )}
    </p>
  )
}
