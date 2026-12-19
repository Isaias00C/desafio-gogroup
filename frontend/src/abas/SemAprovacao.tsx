import { useApi } from '../api.ts'
import Barras from '../componentes/Barras.tsx'
import Cartao from '../componentes/Cartao.tsx'
import Consultado from '../componentes/Consultado.tsx'
import { nomeDoDiaDoTeto } from '../componentes/diaDoTeto.ts'
import FaixaNumeros from '../componentes/FaixaNumeros.tsx'
import ListaLiberados from '../componentes/ListaLiberados.tsx'
import Medidor from '../componentes/Medidor.tsx'
import Tabela from '../componentes/Tabela.tsx'
import Termo from '../componentes/Termo.tsx'
import { dinheiroInteiro, numero, numeroDecimal, plural } from '../formato.ts'
import type { Resumo } from '../tipos.ts'

export default function SemAprovacao() {
  const consulta = useApi<Resumo>('/api/resumo')
  return (
    <div className="tela">
      <h2 className="titulo-dia">
        O que o agente faz automaticamente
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

  return (
    <div className="pilha">
      <p className="alerta">
        <strong>É simulação: nenhum reenvio ou refação sai de verdade.</strong> O valor liberado não é dinheiro a
        mais: o time também o recuperaria, só que mais tarde.
      </p>

      {/* Sem regras válidas, os limites vêm zerados: o aviso do topo explica. */}
      <FaixaNumeros
        itens={[
          {
            id: 'liberados',
            rotulo: 'Liberados pelo agente',
            classe: 'texto-feito',
            valor: plural(regras.liberados, 'pedido', 'pedidos'),
            nota: 'reenvios e refações',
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

      <div className="dupla">
        <Cartao titulo="Casos que precisam de uma pessoa">
          <Barras
            medida="casos"
            formatar={numero}
            linhas={[
              { id: 'antes', rotulo: 'Antes das regras', valor: regras.precisam_de_pessoa_antes, cor: 'var(--neutra)' },
              { id: 'depois', rotulo: 'Com as regras', valor: regras.precisam_de_pessoa },
            ]}
          />
        </Cartao>
        <Cartao titulo="Dias de trabalho do time">
          <Barras
            medida="dias de trabalho"
            formatar={numeroDecimal}
            linhas={[
              { id: 'antes', rotulo: 'Antes das regras', valor: regras.dias_de_trabalho_antes, cor: 'var(--neutra)' },
              { id: 'depois', rotulo: 'Com as regras', valor: regras.dias_de_trabalho },
            ]}
          />
        </Cartao>
      </div>
      <p className="nota">
        Fila inteira, só o que depende de uma pessoa logo de saída, a {numero(resumo.capacidade_dia)} casos por
        dia. Antes das regras, o agente já mandava as mensagens com valor a recuperar. Não entram aqui{' '}
        {plural(resumo.envio_automatico.para_pessoa, 'caso que já esperava', 'casos que já esperavam')} resposta:
        o agente acompanha, e só volta para a fila o que precisar de uma pessoa.
      </p>

      {dias.length === 0 ? (
        <p className="aviso">Nenhum reenvio ou refação sai automaticamente.</p>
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
              nome="Liberados por dia do teto"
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
          titulo={`Por que ${plural(regras.precisam_de_pessoa, 'caso ainda precisa', 'casos ainda precisam')} de uma pessoa`}
          descricao="A regra que segurou cada caso, na fila inteira."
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
