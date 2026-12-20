import { useApi } from '../api.ts'
import Barras from '../componentes/Barras.tsx'
import Cartao from '../componentes/Cartao.tsx'
import Consultado from '../componentes/Consultado.tsx'
import { nomeDoDiaDoTeto } from '../componentes/diaDoTeto.ts'
import FaixaNumeros from '../componentes/FaixaNumeros.tsx'
import FeitoPelaIa from '../componentes/FeitoPelaIa.tsx'
import ListaLiberados from '../componentes/ListaLiberados.tsx'
import Medidor from '../componentes/Medidor.tsx'
import Tabela from '../componentes/Tabela.tsx'
import Termo from '../componentes/Termo.tsx'
import { dinheiroInteiro, numero, numeroDecimal, plural } from '../formato.ts'
import type { Liberados, Resumo } from '../tipos.ts'

export default function SemAprovacao() {
  const consulta = useApi<Resumo>('/api/resumo')
  return (
    <div className="tela">
      <h2 className="titulo-dia">
        O que a IA faz sem aprovação
        <Termo id="liberado" />
      </h2>
      <Consultado consulta={consulta} altura="40rem" vazio={(d) => d.total_excecoes === 0}>
        {(dados) => <Conteudo resumo={dados} />}
      </Consultado>
    </div>
  )
}

function Conteudo({ resumo }: { resumo: Resumo }) {
  const regras = resumo.automacao
  const { por_dia: dias } = regras
  // Todos os dias. Só o total executado interessa aqui.
  const liberados = useApi<Liberados>('/api/liberados?por_pagina=1')

  return (
    <div className="pilha">
      <p className="alerta">
        <strong>Nada chega de verdade ao cliente, à transportadora ou ao CD.</strong> O agente de IA
        decide, as travas do código conferem e o que passa fica como envio simulado. O valor não é dinheiro a mais: o
        time também o recuperaria, só que mais tarde.
      </p>

      {/* Sem regras válidas, os limites vêm zerados: o aviso do topo explica. */}
      <FaixaNumeros
        itens={[
          {
            id: 'liberados',
            rotulo: 'Passaram nas travas',
            valor: plural(regras.liberados, 'pedido', 'pedidos'),
            nota: 'reenvios, refações e reembolsos',
          },
          {
            id: 'executados',
            rotulo: (
              <>
                Já executado pela IA
                <Termo id="execucao" />
              </>
            ),
            classe: 'texto-feito',
            valor: <FeitoPelaIa consulta={liberados} />,
          },
          {
            id: 'gasto',
            rotulo: (
              <>
                Gasto
                <Termo id="custoAcao" />
              </>
            ),
            valor: dinheiroInteiro(regras.gasto),
            nota: dias.length > 1 ? `em ${numero(dias.length)} dias, por causa do teto` : undefined,
          },
          {
            id: 'recuperavel',
            rotulo: (
              <>
                Valor recuperável
                <Termo id="valorRecuperavel" />
              </>
            ),
            valor: dinheiroInteiro(regras.recuperavel),
            nota: 'recuperado mais cedo, não a mais',
          },
          ...(regras.regras_ok
            ? [
                { id: 'limite', rotulo: 'Limite por ação', valor: dinheiroInteiro(regras.limite_por_acao) },
                { id: 'teto', rotulo: 'Teto por dia', valor: dinheiroInteiro(regras.teto_por_dia) },
              ]
            : []),
        ]}
      />

      {liberados.erro && <Consultado consulta={liberados}>{() => null}</Consultado>}

      <div className="dupla">
        <Cartao titulo="Casos na fila do time">
          <Barras
            medida="casos"
            formatar={numero}
            linhas={[
              { id: 'antes', rotulo: 'Só com mensagens automáticas', valor: regras.precisam_de_pessoa_antes, cor: 'var(--neutra)' },
              { id: 'depois', rotulo: 'Agora, com o agente', valor: regras.precisam_de_pessoa },
            ]}
          />
        </Cartao>
        <Cartao titulo="Dias de trabalho do time">
          <Barras
            medida="dias de trabalho"
            formatar={numeroDecimal}
            linhas={[
              { id: 'antes', rotulo: 'Só com mensagens automáticas', valor: regras.dias_de_trabalho_antes, cor: 'var(--neutra)' },
              { id: 'depois', rotulo: 'Agora, com o agente', valor: regras.dias_de_trabalho },
            ]}
          />
        </Cartao>
      </div>
      <p className="nota">
        Fila inteira, só o que depende de uma pessoa logo de saída, a {numero(resumo.capacidade_dia)} casos por
        dia. Os casos que aguardam o agente contam como do time.
        {resumo.envio_automatico.para_pessoa > 0 &&
          ` Não entram aqui ${plural(resumo.envio_automatico.para_pessoa, 'caso que já esperava', 'casos que já esperavam')} resposta: o acompanhamento é automático, e só volta para a fila o que precisar de uma pessoa.`}
      </p>

      {dias.length === 0 ? (
        <p className="aviso">A IA ainda não passou nenhum reenvio, refação ou reembolso nas travas: os casos aguardam o agente ou uma pessoa.</p>
      ) : (
        <>
          <section className="cartao">
            <h3>
              Dia a dia, dentro do teto
              <Termo id="tetoPorDia" />
            </h3>
            <p className="descricao">
              Primeiro sai o que mais recupera. O que não cabe{' '}
              {regras.regras_ok && `no teto de ${dinheiroInteiro(regras.teto_por_dia)} `}fica para o dia seguinte.
            </p>
            <Tabela
              nome="Pedidos da IA por dia do teto"
              itens={dias}
              chave={(d) => String(d.dia)}
              colunas={[
                { id: 'dia', titulo: 'Dia', celula: (d) => nomeDoDiaDoTeto(d.dia, d.data) },
                {
                  id: 'quantidade',
                  titulo: 'Pedidos',
                  numerica: true,
                  total: numero(regras.liberados),
                  celula: (d) => numero(d.quantidade),
                },
                {
                  id: 'gasto',
                  titulo: 'Gasto',
                  numerica: true,
                  total: dinheiroInteiro(regras.gasto),
                  celula: (d) => <Medidor gasto={d.gasto} teto={regras.teto_por_dia} />,
                },
                {
                  id: 'recuperavel',
                  titulo: 'Recuperável',
                  numerica: true,
                  total: dinheiroInteiro(regras.recuperavel),
                  celula: (d) => dinheiroInteiro(d.recuperavel),
                },
              ]}
            />
          </section>
          <ListaLiberados dias={dias} />
        </>
      )}

      {regras.por_regra.length > 0 && (
        <Cartao
          titulo={`O que mantém ${plural(regras.precisam_de_pessoa, 'caso', 'casos')} com o time`}
          descricao="A primeira trava que barrou cada caso, ou a espera pelo agente, na fila inteira."
        >
          <Barras
            medida="casos"
            formatar={numero}
            linhas={regras.por_regra.map((r) => ({ id: r.codigo, rotulo: r.rotulo, valor: r.quantidade }))}
          />
        </Cartao>
      )}

      <Cartao titulo="Outros efeitos das regras">
        <dl className="linhas">
          <div>
            <dt>Mensagens que saem mesmo sem compensar o custo</dt>
            <dd>{numero(regras.enviados_sem_valor)}</dd>
          </div>
          <div>
            <dt>Não enviadas porque custam mais do que salvam, e fora do time</dt>
            <dd>{numero(regras.nao_enviados)}</dd>
          </div>
          <div>
            <dt>Refações que precisam sair de outra impressora, com ou sem aprovação</dt>
            <dd>{numero(regras.outra_impressora)}</dd>
          </div>
        </dl>
      </Cartao>
    </div>
  )
}
