import { numero } from '../formato.ts'
import type { Resumo } from '../tipos.ts'
import { mudarUrl, useParametros } from '../url.ts'
import { lerOrdem, verTodos } from './filtros.ts'
import Link from './Link.tsx'

/** Escolhe entre os pedidos de hoje e todos os casos. */
export default function EscolhaLista({ resumo }: { resumo?: Resumo }) {
  const parametros = useParametros()
  const todos = verTodos(parametros)
  const { campo, direcao } = lerOrdem(parametros)
  const opcoes = [
    { ver: null, rotulo: 'Hoje, do time', total: resumo?.hoje.pedidos, marcada: !todos },
    { ver: 'todos', rotulo: 'Todos os casos', total: resumo?.total_excecoes, marcada: todos },
  ]
  return (
    <div className="escolha">
      <fieldset>
        <legend className="so-leitor">Quais pedidos mostrar</legend>
        {opcoes.map(({ ver, rotulo, total, marcada }) => (
          <label key={rotulo}>
            <input
              type="radio"
              name="lista"
              checked={marcada}
              onChange={() => mudarUrl({ pagina: null, ver })}
            />
            {rotulo}
            {total !== undefined && ` (${numero(total)})`}
          </label>
        ))}
      </fieldset>
      <p>
        {textoDaEscolha(todos, campo === 'posicao' && direcao === 'asc')}
        {!todos && (
          <>
            {' '}
            Os pedidos com mensagem enviada sozinha (simulada) ficam de fora, por isso a numeração salta.{' '}
            <Link href="?aba=resolucao">Ver em resolução</Link>
          </>
        )}
      </p>
    </div>
  )
}

function textoDaEscolha(todos: boolean, naOrdemDaFila: boolean) {
  if (todos) return 'Os alarmes falsos não ocupam a fila: são encerrados em lote.'
  return naOrdemDaFila
    ? 'Comece pelo primeiro: a lista vai do maior valor recuperável para o menor.'
    : 'Siga a numeração da fila. Para voltar à ordem dela, ordene pela fila.'
}
