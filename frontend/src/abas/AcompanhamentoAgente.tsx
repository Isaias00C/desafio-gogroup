import type { ReactNode } from 'react'
import { useApi } from '../api.ts'
import Barras from '../componentes/Barras.tsx'
import Cartao from '../componentes/Cartao.tsx'
import Consultado from '../componentes/Consultado.tsx'
import DiasEmpilhados from '../componentes/DiasEmpilhados.tsx'
import FilaDoTime from '../componentes/FilaDoTime.tsx'
import Link from '../componentes/Link.tsx'
import Medidor from '../componentes/Medidor.tsx'
import Tabela from '../componentes/Tabela.tsx'
import Termo from '../componentes/Termo.tsx'
import { data, dinheiroInteiro, numero, plural } from '../formato.ts'
import type { Acompanhamento } from '../tipos.ts'

export default function AcompanhamentoAgente() {
  // Da lista de pessoas só interessam os totais, que vêm inteiros em qualquer página.
  const consulta = useApi<Acompanhamento>('/api/acompanhamento?por_pagina=1')
  return (
    <div className="tela">
      <h2 className="titulo-dia">Acompanhamento dos casos</h2>
      <Consultado consulta={consulta} altura="40rem" vazio={(d) => d.total_casos === 0 || d.dias.length === 0}>
        {(dados) => <Conteudo dados={dados} />}
      </Consultado>
    </div>
  )
}

function Conteudo({ dados }: { dados: Acompanhamento }) {
  const fim = dados.dias[dados.dias.length - 1]
  const { total: comPessoas, aprovar, assumir } = dados.precisam_de_pessoa_total
  const andamento = fim.aguardando_resposta + fim.aguardando_entrega + fim.aguardando_teto
  const motivos = dados.encerrados_por_motivo.filter((m) => m.quantidade > 0 || m.codigo === 'resolvido')
  const passos = dados.passos_do_agente.toSorted((a, b) => b.quantidade - a.quantidade)
  const partes = [
    { id: 'encerrados', quantidade: fim.encerrado, cor: 'var(--recuperavel)' },
    { id: 'pessoas', quantidade: comPessoas, cor: 'var(--atencao)' },
    { id: 'andamento', quantidade: andamento, cor: 'var(--quantidade)' },
  ]

  return (
    <div className="pilha">
      <p className="alerta">
        <strong>Isto é uma simulação</strong>
        <Termo id="simulacao" /> de {numero(fim.dia)} dias úteis
        <Termo id="diaUtil" />, a partir de {data(dados.dias[0].data)}. Aqui a regra decide cada passo, e a IA só
        lê respostas. Nenhuma mensagem ou reenvio sai de verdade, e mensagem enviada não é caso resolvido
        <Termo id="resolvido" />.
      </p>

      <section className="cartao">
        <p className="chamada">
          <strong>{plural(dados.total_casos, 'caso', 'casos')}</strong> em acompanhamento automático
          <Termo id="acompanhamento" />. No dia {numero(fim.dia)} da simulação ({data(fim.data)}):
        </p>
        <div className="partes partes-grande" aria-hidden="true">
          {partes
            .filter((p) => p.quantidade > 0)
            .map((p) => (
              <span key={p.id} style={{ background: p.cor, flexGrow: p.quantidade }} />
            ))}
        </div>
      </section>

      <div className="trio-cartoes">
        <Situacao
          titulo="Encerrados"
          quantidade={fim.encerrado}
          cor="var(--recuperavel)"
          linhas={motivos.map((m) => ({
            id: m.codigo,
            rotulo: m.codigo === 'resolvido' ? `${m.rotulo}, com efeito confirmado` : m.rotulo,
            quantidade: m.quantidade,
          }))}
        />
        <Situacao
          titulo="Voltaram para a fila do time"
          quantidade={comPessoas}
          cor="var(--atencao)"
          linhas={[
            { id: 'aprovar', rotulo: 'Para aprovar', quantidade: aprovar },
            { id: 'assumir', rotulo: 'Para tratar', quantidade: assumir },
          ]}
        >
          {comPessoas > 0 && (
            <p>
              <Link href="?aba=dia&lista=simulacao">Ver estes casos em Exceções em aberto</Link>
            </p>
          )}
        </Situacao>
        <Situacao
          titulo="Ainda em andamento"
          quantidade={andamento}
          cor="var(--quantidade)"
          linhas={[
            { id: 'resposta', rotulo: 'Aguardando resposta', quantidade: fim.aguardando_resposta },
            { id: 'entrega', rotulo: 'Aguardando entrega', quantidade: fim.aguardando_entrega },
            { id: 'teto', rotulo: 'Aguardando o teto do dia', quantidade: fim.aguardando_teto },
          ]}
        />
      </div>

      <Cartao titulo="Como chegou até aqui">
        <DiasEmpilhados dias={dados.dias} />
      </Cartao>

      <Cartao
        titulo="A fila do time, dia a dia (simulação)"
        descricao="Quando um caso acompanhado precisa de uma pessoa, ele volta para a fila, e o time trata até 150 por dia. A sua lista de hoje não depende desta simulação."
      >
        <FilaDoTime dias={dados.dias} />
        <p className="nota">
          O tratamento pelo time é só uma contagem: aprovações e decisões não são simuladas. Por isso os quadros
          acima somam todos os que voltaram, tratados ou não.
        </p>
      </Cartao>

      <Reenvios dados={dados} />

      <div className="dupla">
        <Cartao titulo="Passos na simulação" descricao={`Decididos pela regra, até ${data(fim.data)}.`}>
          {passos.length === 0 ? (
            <p>Nada até aqui.</p>
          ) : (
            <Barras
              medida="passos"
              formatar={numero}
              linhas={passos.map((p) => ({ id: p.codigo, rotulo: p.rotulo, valor: p.quantidade }))}
            />
          )}
        </Cartao>
        <Leituras {...dados.leituras} />
      </div>
    </div>
  )
}

/** O que saiu automaticamente: os reenvios daqui e o teto do dia, dividido com a fila. */
function Reenvios({ dados }: { dados: Acompanhamento }) {
  const { quantidade, gasto } = dados.reenvios_sem_aprovacao
  const comGasto = dados.dias.filter((d) => d.gasto_sem_aprovacao > 0)
  return (
    <Cartao
      titulo={
        <>
          Gasto automático (simulado)
          <Termo id="liberado" />
        </>
      }
    >
      <p>
        {quantidade === 0 ? (
          'A regra não liberou nenhum reenvio.'
        ) : (
          <>
            A transportadora deu a carga como extraviada e a regra liberou o reenvio de{' '}
            <strong>{plural(quantidade, 'pedido', 'pedidos')}</strong>, com{' '}
            <strong>{dinheiroInteiro(gasto)}</strong> de gasto.
          </>
        )}
      </p>
      {comGasto.length > 0 && (
        <>
          <p className="descricao">
            Tudo o que saiu automaticamente em cada dia, da fila e do acompanhamento, contra o teto de{' '}
            {dinheiroInteiro(dados.teto_por_dia)}
            <Termo id="tetoPorDia" />.
          </p>
          <Tabela
            nome="Gasto automático por dia simulado"
            itens={comGasto}
            chave={(d) => String(d.dia)}
            colunas={[
              {
                id: 'dia',
                titulo: 'Dia',
                celula: (d) => `${d.dia === 0 ? 'Hoje' : `Dia ${numero(d.dia)}`}, ${data(d.data).slice(0, 5)}`,
              },
              {
                id: 'gasto',
                titulo: 'Gasto',
                numerica: true,
                celula: (d) => <Medidor gasto={d.gasto_sem_aprovacao} teto={dados.teto_por_dia} />,
              },
            ]}
          />
        </>
      )}
    </Cartao>
  )
}

type PropsSituacao = {
  titulo: string
  quantidade: number
  cor: string
  linhas: { id: string; rotulo: string; quantidade: number }[]
  children?: ReactNode
}

function Situacao({ titulo, quantidade, cor, linhas, children }: PropsSituacao) {
  return (
    <section className="cartao">
      <h3 className="situacao">
        <span className="numero-grande">{numero(quantidade)}</span>{' '}
        <span>
          <i className="marca" style={{ background: cor }} />
          {titulo}
        </span>
      </h3>
      <dl className="linhas">
        {linhas.map((l) => (
          <div key={l.id}>
            <dt>{l.rotulo}</dt>
            <dd>{numero(l.quantidade)}</dd>
          </div>
        ))}
      </dl>
      {children}
    </section>
  )
}

function Leituras({ por_regra, por_ia }: Acompanhamento['leituras']) {
  const partes = [
    { rotulo: 'Regra', quantidade: por_regra, cor: 'var(--neutra)', classe: 'etiqueta-neutra', nota: 'sem a IA' },
    { rotulo: 'IA', quantidade: por_ia, cor: 'var(--ia)', classe: 'etiqueta-ia', nota: 'lidas pelo modelo' },
  ]
  return (
    <Cartao
      titulo={
        <>
          Quem leu as respostas
          <Termo id="leituras" />
        </>
      }
      descricao="Respostas simuladas de clientes e transportadoras."
    >
      <div className="partes" aria-hidden="true">
        {partes
          .filter((p) => p.quantidade > 0)
          .map((p) => (
            <span key={p.rotulo} style={{ background: p.cor, flexGrow: p.quantidade }} />
          ))}
      </div>
      <ul className="leituras">
        {partes.map((p) => (
          <li key={p.rotulo}>
            <span className={`etiqueta ${p.classe}`}>{p.rotulo}</span> <strong>{numero(p.quantidade)}</strong>{' '}
            {p.quantidade === 1 ? 'resposta' : 'respostas'}, {p.nota}
          </li>
        ))}
      </ul>
    </Cartao>
  )
}
