import { useApi } from '../api.ts'
import Consultado from '../componentes/Consultado.tsx'
import FaixaNumeros from '../componentes/FaixaNumeros.tsx'
import Tabela from '../componentes/Tabela.tsx'
import { dataHora, dinheiroInteiro, numero, plural, porcentagem } from '../formato.ts'
import type { GrupoDaPolitica, Politica as Dados } from '../tipos.ts'

const CONFIANCA = { alta: 'alta', media: 'média', baixa: 'baixa' } as const
const PARA: Record<string, string> = { cliente: 'o cliente', transportadora: 'a transportadora', cd: 'o CD' }

/** O que a IA decidiu para cada grupo de exceções. O código só aplica, dentro das travas. */
export default function Politica() {
  const consulta = useApi<Dados>('/api/politica')
  return (
    <div className="tela">
      <h2 className="titulo-dia">Política da IA</h2>
      <Consultado consulta={consulta} altura="40rem">
        {(dados) => <Conteudo dados={dados} />}
      </Consultado>
    </div>
  )
}

function Conteudo({ dados: { politica, grupos, placar } }: { dados: Dados }) {
  if (!politica || !placar) {
    return (
      <p className="aviso">
        A IA ainda não escreveu a política. Até lá, os casos sem análise individual aguardam o agente: a regra não decide
        no lugar dele.
      </p>
    )
  }
  const resolvidos = grupos.reduce((soma, g) => soma + (g.resolvidos ?? 0), 0)
  return (
    <div className="pilha">
      <p className="nota">
        A IA escolhe a ação de cada grupo de casos, os cuidados para o problema não se repetir e quem trata. O código
        aplica a decisão pedido a pedido, faz as contas e barra o que passa dos limites. A regra antiga serve só de
        comparação.
      </p>
      <FaixaNumeros
        itens={[
          {
            id: 'cobertos',
            rotulo: 'Casos com decisão da IA',
            valor: `${numero(placar.cobertos)} de ${numero(placar.total)}`,
            nota: `${numero(politica.diretrizes)} de ${plural(grupos.length, 'grupo decidido', 'grupos decididos')}`,
          },
          {
            id: 'resolvidos',
            rotulo: 'Passaram nas travas',
            valor: numero(resolvidos),
            nota: 'sem precisar de uma pessoa',
          },
          {
            id: 'diferentes',
            rotulo: 'Diferente da regra',
            valor: numero(placar.acoes_diferentes),
            nota: `casos com outra ação; ${numero(placar.com_cuidado)} com um cuidado a mais`,
          },
        ]}
      />
      <Placar placar={placar} />
      <div className="cartao cartao-tabela">
        <Tabela<GrupoDaPolitica>
          nome="O que a IA decidiu para cada grupo"
          itens={grupos}
          chave={(g) => g.codigo}
          colunas={[
            {
              id: 'grupo',
              titulo: 'Grupo',
              celula: (g) => (
                <>
                  {g.rotulo}
                  <small>{plural(g.casos, 'caso', 'casos')}</small>
                </>
              ),
            },
            { id: 'decisao', titulo: 'Decisão', longa: true, celula: (g) => <Decisao grupo={g} /> },
            { id: 'motivo', titulo: 'Motivo', longa: true, celula: (g) => <Motivo grupo={g} /> },
            { id: 'risco', titulo: 'Em risco', numerica: true, celula: (g) => dinheiroInteiro(g.valor_em_risco) },
            { id: 'resultado', titulo: 'Agente / pessoa', numerica: true, celula: quemTratou },
          ]}
        />
      </div>
      <p className="nota">
        Escrita em {dataHora(politica.feito_em)}
        {politica.modelo && ` com o modelo ${politica.modelo}`}, depois de {plural(politica.simulacoes, 'simulação', 'simulações')}{' '}
        que a própria IA pediu. O texto do motivo e dos e-mails é dela; os números são do código. Um caso com análise
        individual segue a análise, não a política.
      </p>
    </div>
  )
}

function Decisao({ grupo: { diretriz } }: { grupo: GrupoDaPolitica }) {
  if (!diretriz) return <span className="etiqueta etiqueta-neutra">Aguarda o agente</span>
  return (
    <>
      <strong>{diretriz.acao_rotulo}</strong>
      {diretriz.reembolsos > 0 && diretriz.reembolsar_ate && (
        <small className="caso-regra">
          Reembolsar até {dinheiroInteiro(diretriz.reembolsar_ate)}: {plural(diretriz.reembolsos, 'caso', 'casos')}
        </small>
      )}
      {diretriz.cuidados.map((cuidado) => (
        <small key={cuidado} className="caso-regra">
          {cuidado}
        </small>
      ))}
    </>
  )
}

function Motivo({ grupo: { diretriz, rotulo } }: { grupo: GrupoDaPolitica }) {
  if (!diretriz) return '—'
  return (
    <>
      {diretriz.motivo}
      <small className="caso-regra">Confiança declarada pela IA: {CONFIANCA[diretriz.confianca]}</small>
      {diretriz.mensagens.map((m) => (
        <details key={m.acao_rotulo} className="recolhido">
          <summary>
            Ver o e-mail para {PARA[m.destinatario] ?? 'o destinatário'}
            <span className="so-leitor">
              {' '}
              de {rotulo}, {m.acao_rotulo}
            </span>
          </summary>
          <div className="caso-mensagem">
            <p>
              <strong>Assunto:</strong> {m.assunto}
            </p>
            <p className="caso-mensagem-texto">{m.texto}</p>
            <small>O código troca o que está entre chaves pelos dados de cada pedido.</small>
          </div>
        </details>
      ))}
    </>
  )
}

const quemTratou = (g: GrupoDaPolitica) =>
  g.diretriz ? `${numero(g.resolvidos ?? 0)} / ${numero(g.para_pessoa ?? 0)}` : '—'

function Placar({ placar }: { placar: NonNullable<Dados['placar']> }) {
  const { faixas, ganha_a_partir_de: virada, sujeitos_a_repetir: sujeitos } = placar
  return (
    <>
      <div className="cartao cartao-tabela">
        <Tabela
          nome="Valor recuperado conforme a chance de o mesmo problema se repetir"
          itens={faixas}
          chave={(f) => String(f.chance)}
          colunas={[
            {
              id: 'chance',
              titulo: 'Chance de o problema se repetir',
              celula: (f) => (f.chance === 0 ? 'Nunca se repete' : porcentagem(f.chance)),
            },
            { id: 'regra', titulo: 'Só a regra', numerica: true, celula: (f) => dinheiroInteiro(f.regra) },
            {
              id: 'cuidados',
              titulo: 'Regra com cuidados escritos à mão',
              numerica: true,
              celula: (f) => dinheiroInteiro(f.regra_com_cuidados),
            },
            { id: 'ia', titulo: 'Política da IA', numerica: true, celula: (f) => <strong>{dinheiroInteiro(f.ia)}</strong> },
          ]}
        />
      </div>
      <p className="nota">
        Os dados não dizem quanto um problema se repete, por isso a tabela mostra várias chances. {quandoGanha(virada.regra)}{' '}
        Reenviar pela mesma transportadora, impressora ou lote que causou o problema deixa{' '}
        {plural(sujeitos.regra, 'caso exposto', 'casos expostos')} na regra, {numero(sujeitos.regra_com_cuidados)} na regra
        com cuidados e {numero(sujeitos.ia)} na política da IA. A conta trata a fila inteira de uma vez, sem a espera,
        e supõe que o cuidado certo evita a repetição. Uma regra escrita à mão com os mesmos cuidados empataria: o que a IA
        faz é encontrá-los sozinha.
      </p>
    </>
  )
}

function quandoGanha(chance: number | null) {
  if (chance === null) return 'Nesta conta, a política da IA não passa a regra em nenhuma chance.'
  if (chance === 0) return 'A política da IA recupera pelo menos o mesmo que a regra em todas elas.'
  return `A política da IA recupera mais que a regra quando a chance passa de ${porcentagem(chance)}; abaixo disso, recupera menos.`
}
