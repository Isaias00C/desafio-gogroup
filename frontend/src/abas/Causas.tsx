import { useApi } from '../api.ts'
import Consultado from '../componentes/Consultado.tsx'
import FaixaNumeros from '../componentes/FaixaNumeros.tsx'
import Pilulas from '../componentes/Pilulas.tsx'
import Tabela from '../componentes/Tabela.tsx'
import Termo from '../componentes/Termo.tsx'
import { dinheiroInteiro, numero, percentual, plural } from '../formato.ts'
import type { Causa, Causas as Dados } from '../tipos.ts'
import { mudarUrl, useParametros } from '../url.ts'

// O que sobra dos tipos que têm causa de processo. Não é uma causa, então fica à parte.
const SOBRA = 'fora_dos_padroes'

export default function Causas() {
  const consulta = useApi<Dados>('/api/causas')
  return (
    <div className="tela">
      <h2 className="titulo-dia">Causas</h2>
      <Consultado consulta={consulta} altura="40rem" vazio={(d) => d.causas.length === 0}>
        {(dados) => <Conteudo dados={dados} />}
      </Consultado>
    </div>
  )
}

function Conteudo({ dados }: { dados: Dados }) {
  const causas = dados.causas
    .filter((c) => c.codigo !== SOBRA)
    .toSorted((a, b) => b.valor_em_risco - a.valor_em_risco)
  const processo = causas.filter((c) => c.tratamento === 'processo')
  const casoACaso = causas.filter((c) => c.tratamento === 'caso_a_caso')
  const sobra = dados.causas.find((c) => c.codigo === SOBRA)
  // O grupo escolhido fica em `grupo` na URL.
  const grupo: Causa['tratamento'] =
    useParametros().get('grupo') === 'caso_a_caso' ? 'caso_a_caso' : 'processo'
  const { resumo } = dados
  const maior = processo[0]

  return (
    <div className="pilha">
      <p className="alerta">
        <strong>Concentração de casos não é taxa de falha.</strong> Os dados não têm o total de pedidos da
        operação, então não dá para saber quem falha mais em proporção.
      </p>

      <FaixaNumeros
        itens={[
          {
            id: 'processo',
            rotulo: (
              <>
                Exige mudar o processo
                <Termo id="causaProcesso" />
              </>
            ),
            valor: dinheiroInteiro(resumo.processo.valor_em_risco),
            nota: `em risco, ${plural(resumo.processo.quantidade, 'pedido', 'pedidos')}`,
          },
          {
            id: 'caso',
            rotulo: 'Resolve-se caso a caso',
            valor: dinheiroInteiro(resumo.caso_a_caso.valor_em_risco),
            nota: `em risco, ${plural(resumo.caso_a_caso.quantidade, 'pedido', 'pedidos')}`,
          },
          ...(maior
            ? [
                {
                  id: 'maior',
                  rotulo: 'Maior concentração de risco',
                  valor: maior.titulo,
                  nota: `${dinheiroInteiro(maior.valor_em_risco)} em risco`,
                },
              ]
            : []),
        ]}
      />

      <Pilulas
        nome="Quais causas mostrar"
        opcoes={[
          { id: 'processo', rotulo: 'Mudar o processo', total: processo.length },
          { id: 'caso_a_caso', rotulo: 'Caso a caso', total: casoACaso.length },
        ]}
        ativa={grupo}
        escolher={(id) => mudarUrl({ grupo: id === 'processo' ? null : id })}
      />

      {grupo === 'processo' ? (
        <>
          <Processo causas={processo} />
          <p className="nota">
            Em ordem de valor em risco, a perda se ninguém tratar
            <Termo id="valorEmRisco" />. Tratar pedido a pedido não basta: enquanto a origem não mudar, novas
            exceções chegam.
          </p>
          <details className="cartao dobra">
            <summary>Resolvem-se caso a caso: {dinheiroInteiro(resumo.caso_a_caso.valor_em_risco)}</summary>
            <div className="dobra-corpo">
              <CasoACaso causas={casoACaso} sobra={sobra} />
            </div>
          </details>
        </>
      ) : (
        <div className="cartao cartao-tabela">
          <CasoACaso causas={casoACaso} sobra={sobra} />
        </div>
      )}
    </div>
  )
}

function Processo({ causas }: { causas: Causa[] }) {
  if (causas.length === 0) return <p className="aviso">Nenhuma causa de processo encontrada.</p>
  return (
    <div className="cartao cartao-tabela">
      <Tabela
        nome="Causas de processo"
        itens={causas}
        chave={(c) => c.codigo}
        colunas={[
          {
            id: 'causa',
            titulo: 'Onde se concentra',
            celula: (c) => (
              <>
                {c.titulo}
                <small>{c.excecao}</small>
              </>
            ),
          },
          { id: 'parte', titulo: 'Parte dos casos do tipo', celula: (c) => <Parte causa={c} /> },
          {
            id: 'risco',
            titulo: 'Em risco',
            numerica: true,
            celula: (c) => <strong>{dinheiroInteiro(c.valor_em_risco)}</strong>,
          },
          { id: 'acao', titulo: 'O que mudar', longa: true, celula: (c) => c.acao },
          {
            id: 'responsavel',
            titulo: 'Responsável',
            celula: (c) => <span className="etiqueta etiqueta-valor etiqueta-quebra">{c.responsavel}</span>,
          },
        ]}
      />
    </div>
  )
}

function Parte({ causa }: { causa: Causa }) {
  // Quando a causa abrange todos os casos do tipo, não há concentração para mostrar.
  if (causa.casos >= causa.total) return <>{plural(causa.casos, 'caso', 'casos')}</>
  return (
    <div className="parte-do-tipo">
      <span className="trilho" aria-hidden="true">
        <span style={{ width: `${causa.percentual}%` }} />
      </span>
      <span>
        <strong>{percentual(causa.percentual)}</strong> · {numero(causa.casos)} de {numero(causa.total)}
      </span>
    </div>
  )
}

function CasoACaso({ causas, sobra }: { causas: Causa[]; sobra?: Causa }) {
  return (
    <>
      {causas.length === 0 ? (
        <p>Nenhuma causa neste grupo.</p>
      ) : (
        <Tabela
          nome="Resolvem-se caso a caso"
          itens={causas}
          chave={(c) => c.codigo}
          colunas={[
            { id: 'causa', titulo: 'Causa', celula: (c) => c.titulo },
            { id: 'pedidos', titulo: 'Pedidos', numerica: true, celula: (c) => numero(c.casos) },
            {
              id: 'risco',
              titulo: 'Em risco',
              numerica: true,
              celula: (c) => dinheiroInteiro(c.valor_em_risco),
            },
            { id: 'acao', titulo: 'O que fazer', longa: true, celula: (c) => c.acao },
            { id: 'responsavel', titulo: 'Responsável', celula: (c) => c.responsavel },
          ]}
        />
      )}
      {sobra && (
        <p className="nota">
          O total “caso a caso” inclui {plural(sobra.casos, 'pedido', 'pedidos')} (
          {dinheiroInteiro(sobra.valor_em_risco)} em risco) de tipos que têm causa de processo, mas não seguem
          o padrão dela. É o que sobra, não uma causa.
        </p>
      )}
    </>
  )
}
