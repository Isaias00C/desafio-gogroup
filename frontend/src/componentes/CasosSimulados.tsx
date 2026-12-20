import { useEffect, useRef } from 'react'
import { foiAprovado, useAprovacoes } from '../aprovacoes.ts'
import type { Consulta } from '../api.ts'
import { data, numero, plural } from '../formato.ts'
import type { Acompanhamento } from '../tipos.ts'
import { mudarUrl } from '../url.ts'
import Consultado from './Consultado.tsx'
import Decisao from './Decisao.tsx'
import Link from './Link.tsx'
import Paginacao from './Paginacao.tsx'
import TabelaCasos, { type Coluna } from './TabelaCasos.tsx'
import Termo from './Termo.tsx'

type Props = { consulta: Consulta<Acompanhamento>; pagina: number; porPagina: number; voltar: string }

/**
 * Casos que passaram a precisar de uma pessoa em dias simulados depois de 30/09.
 * Ficam à parte do que depende do operador hoje. A API manda uma página por vez.
 */
export default function CasosSimulados({ consulta, voltar, ...paginacao }: Props) {
  const titulo = useRef<HTMLHeadingElement>(null)

  // Quem chega pelo link começa a leitura pelo título desta parte.
  useEffect(() => titulo.current?.focus({ preventScroll: true }), [])

  return (
    <>
      <p>
        <Link href={voltar}>← Voltar para Exceções em aberto</Link>
      </p>
      <h2 className="titulo-dia" ref={titulo} tabIndex={-1}>
        Na simulação: casos que vão precisar de você
        <Termo id="simulacao" />
      </h2>
      <p className="alerta">
        <strong>Não são de hoje.</strong> Vêm dos dias simulados depois de 30/09. Aprovar não executa nada, fica só
        neste navegador e não muda a simulação.
      </p>
      <Consultado consulta={consulta} altura="24rem">
        {(dados) => <Lista dados={dados} {...paginacao} />}
      </Consultado>
    </>
  )
}

type Linha = Acompanhamento['precisam_de_pessoa'][number]

function Lista({ dados, pagina, porPagina }: { dados: Acompanhamento; pagina: number; porPagina: number }) {
  const inicio = useRef<HTMLDivElement>(null)
  const { total, aprovar, assumir } = dados.precisam_de_pessoa_total
  const aprovacoes = useAprovacoes()
  const itens = dados.precisam_de_pessoa.filter((c) => !foiAprovado(aprovacoes, `simulacao:${c.order_id}`, c.acao))

  function irPara(nova: number) {
    mudarUrl({ pag_sim: nova === 1 ? null : String(nova) })
    if ((inicio.current?.getBoundingClientRect().top ?? 0) < 0) inicio.current?.scrollIntoView({ block: 'start' })
  }

  const colunas: Coluna<Linha>[] = [
    { id: 'codigo', titulo: 'Código', celula: (c) => c.order_id },
    {
      id: 'acao',
      titulo: 'Ação e regra',
      celula: (c) => (
        <>
          {c.acao_rotulo}
          <small className="caso-regra">{c.motivo}</small>
        </>
      ),
    },
    {
      id: 'dia',
      titulo: 'Dia simulado',
      celula: (c) => {
        const quando = dados.dias.find((d) => d.dia === c.desde_dia)?.data
        return (
          <span className="etiqueta etiqueta-simulado">
            Dia {numero(c.desde_dia)}
            {quando && `, ${data(quando).slice(0, 5)}`}
          </span>
        )
      },
    },
    {
      id: 'decisao',
      titulo: 'O que fazer',
      celula: (c) => (
        <Decisao
          codigo={c.order_id}
          tipo={c.tipo}
          acao={c.acao}
          acaoRotulo={c.acao_rotulo}
          chave={`simulacao:${c.order_id}`}
        />
      ),
    },
  ]

  if (total === 0) return <p className="aviso">Nenhum caso da simulação precisa de uma pessoa.</p>

  return (
    <div className="pilha" ref={inicio}>
      <p>
        <strong>{plural(total, 'caso', 'casos')}</strong>: {numero(aprovar)} para aprovar e {numero(assumir)} para
        tratar.
      </p>
      {itens.length < dados.precisam_de_pessoa.length && (
        <p className="aviso" role="status">
          Os que você aprovou nesta página estão em <Link href="?aba=ia">Exceções tratadas</Link>.
        </p>
      )}
      {dados.precisam_de_pessoa.length === 0 ? (
        <div className="aviso">
          <p>Esta página da lista não existe.</p>
          <button type="button" className="botao" onClick={() => irPara(1)}>
            Ir para a primeira
          </button>
        </div>
      ) : (
        <>
          <TabelaCasos
            nome="Casos da simulação"
            colunas={colunas}
            itens={itens}
            chave={(c) => c.order_id}
          />
          <div className="rodape-dia">
            <Paginacao
              nome="Páginas dos casos simulados"
              pagina={pagina}
              porPagina={porPagina}
              total={total}
              irPara={irPara}
            />
          </div>
        </>
      )}
    </div>
  )
}
