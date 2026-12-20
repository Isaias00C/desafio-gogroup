import { useRef } from 'react'
import { useApi } from '../api.ts'
import { dataHora, numero, numeroDecimal, plural } from '../formato.ts'
import { nomeDaTrava } from '../travas.ts'
import type { Analises, Resumo, SituacaoAnalise } from '../tipos.ts'
import { mudarUrl, paginaDe, useParametros } from '../url.ts'
import Analisando from './Analisando.tsx'
import Barras from './Barras.tsx'
import Cartao from './Cartao.tsx'
import Consultado from './Consultado.tsx'
import IndicadorIA, { MarcasDeTrava } from './IndicadorIA.tsx'
import Link from './Link.tsx'
import Paginacao from './Paginacao.tsx'
import Pilulas from './Pilulas.tsx'
import UltimaRodada from './UltimaRodada.tsx'

const POR_PAGINA = 10

const CONFIANCA = { alta: 'alta', media: 'média', baixa: 'baixa' } as const

/** O destino do caso que passou. Os envios são simulados: nada chega a ninguém. */
const COMO = {
  mensagem: 'Registrado como envio simulado',
  acompanhamento: 'Pode seguir em acompanhamento',
  registro: 'Só fica registrado, sem envio',
  reembolso: 'Reembolso registrado como envio simulado',
  encerramento: 'Pode ser encerrado como alarme falso',
}

/** O que a IA analisou: quanto passou nas travas, o que barrou e o porquê de cada caso. */
export default function AnalisesDaIA() {
  const parametros = useParametros()
  const pedida = parametros.get('situacao')
  const situacao: SituacaoAnalise | null = pedida === 'passou' || pedida === 'precisa_de_voce' ? pedida : null
  const pagina = paginaDe(parametros, 'pag_ia')
  const inicio = useRef<HTMLDivElement>(null)
  const resumo = useApi<Resumo>('/api/resumo').dados
  const consulta = useApi<Analises>(
    `/api/analises?por_pagina=${POR_PAGINA}&pagina=${pagina}${situacao ? `&situacao=${situacao}` : ''}`,
  )

  function irPara(nova: number) {
    mudarUrl({ pag_ia: nova === 1 ? null : String(nova) })
    // Só rola se o começo da lista ficou para cima da tela.
    if ((inicio.current?.getBoundingClientRect().top ?? 0) < 0) inicio.current?.scrollIntoView({ block: 'start' })
  }

  // Um servidor sem a rota responde 404 com um texto técnico, que não vai para a tela.
  if (consulta.status === 404) {
    return (
      <div className="aviso" role="alert">
        <p>
          <strong>A análise da IA ainda não está disponível neste servidor.</strong>
        </p>
        <button type="button" className="botao" onClick={consulta.tentarDeNovo}>
          Tentar de novo
        </button>
      </div>
    )
  }

  return (
    <Consultado consulta={consulta} altura="30rem">
      {({ contagem, travas, total, itens, ultima_rodada: rodada }) => {
        if (contagem.analisados === 0) return <p className="aviso">Nenhum caso analisado ainda: eles aguardam o agente.</p>
        const partes = [
          { id: 'passou', quantidade: contagem.passou, cor: 'var(--ia)', rotulo: 'passaram nas travas' },
          { id: 'voce', quantidade: contagem.precisa_de_voce, cor: 'var(--atencao)', rotulo: 'precisam de você' },
        ]
        return (
          <div className="pilha">
            <section className="cartao">
              <p>
                A IA analisou <strong>{plural(contagem.analisados, 'caso', 'casos')}</strong>.
              </p>
              <UltimaRodada rodada={rodada} />
              {resumo && (
                <p>
                  <strong>Vantagem do AI-first:</strong> na fila inicial, o time trata{' '}
                  {numero(resumo.capacidade_dia)} exceções por dia e leva {numeroDecimal(resumo.dias_de_fila)} dias úteis
                  para chegar ao fim dela. A IA não tem esse teto: analisa a fila em horas, e a pessoa fica com o que
                  as travas barram.
                </p>
              )}
              <div className="partes partes-grande" aria-hidden="true">
                {partes
                  .filter((p) => p.quantidade > 0)
                  .map((p) => (
                    <span key={p.id} style={{ background: p.cor, flexGrow: p.quantidade }} />
                  ))}
              </div>
              <ul className="legenda-analise">
                {partes.map((p) => (
                  <li key={p.id}>
                    <i className="marca" style={{ background: p.cor }} aria-hidden="true" />
                    <strong>{numero(p.quantidade)}</strong> {p.rotulo}
                  </li>
                ))}
              </ul>
              <p className="nota">
                A decisão da IA vale na fila e nos totais, mesmo quando é diferente da regra. O que passa nas
                travas fica registrado como envio simulado: nada chega de verdade a ninguém. <Link href="?aba=dia">Ver a fila de hoje</Link>
              </p>
            </section>

            {travas.length > 0 && (
              <Cartao titulo="Travas que barraram" descricao="Um caso pode cair em mais de uma trava.">
                <Barras
                  medida="casos"
                  formatar={numero}
                  cor="var(--atencao)"
                  linhas={travas.map((t) => ({ id: t.codigo, rotulo: nomeDaTrava(t), valor: t.casos }))}
                />
              </Cartao>
            )}

            <div className="pilha" ref={inicio}>
              <Pilulas
                nome="Quais análises mostrar"
                opcoes={[
                  { id: null, rotulo: 'Todas', total: contagem.analisados },
                  { id: 'passou', rotulo: 'Passou nas travas', total: contagem.passou },
                  { id: 'precisa_de_voce', rotulo: 'Precisa de você', total: contagem.precisa_de_voce },
                ]}
                ativa={situacao}
                escolher={(id) => mudarUrl({ situacao: id, pag_ia: null })}
              />
              {total === 0 ? (
                <p className="aviso">Nenhum caso neste filtro.</p>
              ) : itens.length === 0 ? (
                <div className="aviso">
                  <p>Esta página da lista não existe.</p>
                  <button type="button" className="botao" onClick={() => irPara(1)}>
                    Ir para a primeira
                  </button>
                </div>
              ) : (
                <>
                  <ul className="analises" aria-label="Casos analisados pela IA">
                    {itens.map((caso) => (
                      <Item key={caso.order_id} caso={caso} />
                    ))}
                  </ul>
                  <Paginacao
                    nome="Páginas das análises"
                    pagina={pagina}
                    porPagina={POR_PAGINA}
                    total={total}
                    irPara={irPara}
                  />
                </>
              )}
            </div>
          </div>
        )
      }}
    </Consultado>
  )
}

function Item({ caso }: { caso: Analises['itens'][number] }) {
  return (
    <li>
      <div className="analises-caso">
        <strong>{caso.order_id}</strong>
        <Analisando pedido={caso.order_id} />
        <small>Analisado em {dataHora(caso.feito_em)}</small>
        <IndicadorIA analise={caso} />
      </div>
      <div className="analises-porque">
        <strong>{caso.acao_rotulo ?? 'Sem ação recomendada'}</strong>
        {caso.como && <small>{COMO[caso.como]}</small>}
        {caso.travas.length > 0 && (
          <span className="fila-marcas">
            <MarcasDeTrava travas={caso.travas} />
          </span>
        )}
        {caso.justificativa && (
          <p>
            <span className="etiqueta etiqueta-ia">IA</span> {caso.justificativa}
          </p>
        )}
        {caso.confianca && <small>Confiança declarada: {CONFIANCA[caso.confianca]}</small>}
        {caso.mensagem && (
          <details className="recolhido">
            <summary>
              Ver a mensagem<span className="so-leitor"> do caso {caso.order_id}</span>
            </summary>
            <div className="caso-mensagem">
              <p>
                <strong>Assunto:</strong> {caso.mensagem.assunto}
              </p>
              <p className="caso-mensagem-texto">{caso.mensagem.texto}</p>
              <small>
                Escrita pela IA. {caso.situacao === 'passou' ? 'O envio é só simulado.' : 'Não foi enviada.'}
              </small>
            </div>
          </details>
        )}
      </div>
    </li>
  )
}
