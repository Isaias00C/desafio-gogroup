import { useApi, type Consulta } from '../api.ts'
import Abas from '../componentes/Abas.tsx'
import AtendidosAgente from '../componentes/AtendidosAgente.tsx'
import CasosSimulados from '../componentes/CasosSimulados.tsx'
import Consultado from '../componentes/Consultado.tsx'
import Link from '../componentes/Link.tsx'
import Pendencias, { POR_PAGINA } from '../componentes/Pendencias.tsx'
import ResumoDia from '../componentes/ResumoDia.tsx'
import { dinheiroInteiro, numero, plural } from '../formato.ts'
import type { Acompanhamento, Briefing, CasosAtendidos, Pendencias as DadosPendencias } from '../tipos.ts'
import { mudarUrl, useParametros } from '../url.ts'

/** Endereço desta aba com ou sem a lista da simulação, mantendo o filtro e a página de cada uma. */
function endereco(parametros: URLSearchParams, lista: 'simulacao' | null) {
  const novos = new URLSearchParams(parametros)
  novos.set('aba', 'dia')
  if (lista) novos.set('lista', lista)
  else novos.delete('lista')
  return `?${novos}`
}

export default function MeuDia() {
  const parametros = useParametros()
  const simulacao = parametros.get('lista') === 'simulacao'
  const pagina = paginaDe(parametros, 'pag_sim')
  const aba = parametros.get('lista') === 'agente' ? 'agente' : 'tudo'
  const paginaAgente = paginaDe(parametros, 'pag_agente')
  const briefing = useApi<Briefing>('/api/briefing')
  // Os casos do dia vêm todos de uma vez (até 150): a tela mostra poucos por página.
  const pendencias = useApi<DadosPendencias>('/api/pendencias?por_pagina=150')
  // Os simulados passam de 150: vêm da API uma página por vez.
  const acompanhamento = useApi<Acompanhamento>(`/api/acompanhamento?por_pagina=${POR_PAGINA}&pagina=${pagina}`)
  // Buscada nas duas abas, porque o total dela aparece no nome da aba.
  const atendidos = useApi<CasosAtendidos>(
    `/api/acompanhamento/casos?pagina=${paginaAgente}&por_pagina=${POR_PAGINA}`,
  )

  if (simulacao) {
    return (
      <div className="tela">
        <CasosSimulados
          consulta={acompanhamento}
          pagina={pagina}
          porPagina={POR_PAGINA}
          voltar={endereco(parametros, null)}
        />
      </div>
    )
  }

  const link = <LinkSimulacao consulta={acompanhamento} href={endereco(parametros, 'simulacao')} />
  const comTotal = (rotulo: string, total?: number) => (total === undefined ? rotulo : `${rotulo} (${numero(total)})`)

  return (
    <div className="tela">
      <h2 className="titulo-dia">Meu dia</h2>
      <ResumoDia briefing={briefing} pendencias={pendencias} />
      <Abas
        nome="Listas do dia"
        classe="abas-lista"
        opcoes={[
          { id: 'tudo', rotulo: comTotal('Tudo', pendencias.dados?.total) },
          { id: 'agente', rotulo: comTotal('Atendido pelo agente de IA', atendidos.dados?.total) },
        ]}
        ativa={aba}
        escolher={(id) => id !== aba && mudarUrl({ lista: id === 'agente' ? id : null })}
        prefixo="lista"
        painel="painel-lista"
      />
      <div id="painel-lista" className="pilha" role="tabpanel" aria-labelledby={`lista-${aba}`}>
        {aba === 'agente' ? (
          <AtendidosAgente consulta={atendidos} pagina={paginaAgente} porPagina={POR_PAGINA} />
        ) : (
          <>
            {!!briefing.dados?.numeros.feito.liberados && <Liberados {...briefing.dados.numeros.feito} />}
            <Consultado consulta={pendencias} altura="30rem">
              {(dados) => <Pendencias dados={dados} link={link} />}
            </Consultado>
            {/* Sem a lista de hoje, o caminho para a simulação continua na tela. */}
            {!pendencias.dados && <div className="rodape-dia">{link}</div>}
          </>
        )}
      </div>
    </div>
  )
}

const paginaDe = (parametros: URLSearchParams, nome: string) =>
  Math.max(1, Number.parseInt(parametros.get(nome) ?? '', 10) || 1)

/** O que o agente libera hoje não entra na lista: aqui fica o caminho para conferir. */
function Liberados({ liberados, gasto_liberado }: Briefing['numeros']['feito']) {
  return (
    <p className="descricao">
      Fora da sua lista: hoje o agente libera{' '}
      <strong>{plural(liberados, 'reenvio ou refação', 'reenvios e refações')}</strong> automaticamente (simulado),
      com {dinheiroInteiro(gasto_liberado)} de gasto. <Link href="?aba=liberados&dia_teto=1">Ver quais</Link>
    </p>
  )
}

function LinkSimulacao({ consulta, href }: { consulta: Consulta<Acompanhamento>; href: string }) {
  return (
    <Consultado consulta={consulta} altura="2.75rem">
      {(dados) => {
        const { total } = dados.precisam_de_pessoa_total
        if (total === 0) return <p>Na simulação, nenhum caso vai precisar de você.</p>
        return (
          <Link href={href} className="link-simulacao">
            Na simulação: {plural(total, 'caso vai', 'casos vão')} precisar de você
          </Link>
        )
      }}
    </Consultado>
  )
}
