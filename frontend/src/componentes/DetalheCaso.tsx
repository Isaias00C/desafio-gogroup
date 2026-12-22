import { useEffect, useRef } from 'react'
import { useApi } from '../api.ts'
import { fecharCaso } from '../caso.ts'
import { numero } from '../formato.ts'
import type { DetalheCaso as Dados } from '../tipos.ts'
import Analisando from './Analisando.tsx'
import AnaliseAoVivo from './AnaliseAoVivo.tsx'
import AnaliseIA from './AnaliseIA.tsx'
import CasoDados from './CasoDados.tsx'
import Consultado from './Consultado.tsx'
import RodapeCaso from './RodapeCaso.tsx'
import SugestaoAgente from './SugestaoAgente.tsx'

/** O caso escolhido na lista, numa janela modal: o resto da página fica inerte enquanto ela está aberta. */
export default function CasoAberto({ pedido }: { pedido: string }) {
  const janela = useRef<HTMLDialogElement>(null)
  const consulta = useApi<Dados>(`/api/pendencias/${encodeURIComponent(pedido)}`)
  const caso = consulta.dados

  useEffect(() => {
    if (!janela.current?.open) janela.current?.showModal()
  }, [])

  return (
    <dialog
      ref={janela}
      className="caso-aberto"
      aria-labelledby="titulo-caso"
      // Esc: quem fecha é a URL, que tira a janela da tela.
      onCancel={(e) => {
        e.preventDefault()
        fecharCaso()
      }}
      onClose={(e) => !e.currentTarget.open && fecharCaso()}
      // Só o clique no fundo tem a própria janela como alvo.
      onClick={(e) => e.target === e.currentTarget && fecharCaso()}
    >
      <div className="caso-janela">
        <header className="caso-topo">
          <div>
            <div className="caso-linha">
              <h3 id="titulo-caso">
                <span className="so-leitor">Caso </span>
                {pedido}
              </h3>
              <Analisando pedido={pedido} />
              {caso && (
                <span className={caso.tipo === 'aprovar' ? 'etiqueta etiqueta-atencao' : 'etiqueta etiqueta-neutra'}>
                  {caso.tipo === 'aprovar' ? 'Precisa da sua aprovação' : 'Para você tratar'}
                </span>
              )}
            </div>
            {caso && <Apoio caso={caso} />}
          </div>
          <button type="button" className="botao caso-fechar" onClick={fecharCaso}>
            <span aria-hidden="true">✕</span>
            <span className="so-leitor">Fechar</span>
          </button>
        </header>
        <div className="caso-rolagem">
          {consulta.status === 404 ? (
            <div className="aviso" role="alert">
              <p>
                <strong>Esse caso saiu da lista de hoje.</strong>
              </p>
            </div>
          ) : (
            <Consultado consulta={consulta} altura="18rem">
              {(dados) => (
                <>
                  <div className="caso-corpo">
                    <CasoDados caso={dados} />
                    <div className="caso-direita">
                      {dados.analise_ia !== undefined && <AnaliseIA analise={dados.analise_ia} />}
                      {dados.pode_analisar && <AnaliseAoVivo pedido={dados.order_id} emVigor={dados.analise_ia} />}
                      <SugestaoAgente caso={dados} />
                    </div>
                  </div>
                  <RodapeCaso caso={dados} />
                </>
              )}
            </Consultado>
          )}
        </div>
      </div>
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
