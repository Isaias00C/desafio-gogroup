import type { ReactNode } from 'react'
import Analisando from './Analisando.tsx'

/** `id` vira a classe `col-<id>`, que dá a largura e o lugar de cada célula na tela estreita. */
export type Coluna<T> = {
  id: 'fila' | 'codigo' | 'acao' | 'esforco' | 'porque' | 'ia' | 'dia' | 'decisao' | 'execucao'
  titulo: ReactNode
  celula: (item: T) => ReactNode
}

type Props<T> = {
  nome: string
  colunas: Coluna<T>[]
  itens: T[]
  /** O número do pedido: também liga a linha ao indicador de análise. */
  chave: (item: T) => string
  /** O que identifica a linha, quando o mesmo pedido pode aparecer em mais de uma. Sem ela, vale `chave`. */
  linha?: (item: T) => string
  /** Arranjo próprio das células na tela estreita (classe em index.css). */
  classe?: string
  /** Clique na linha. O teclado chega pelo botão que a célula do código deve ter. */
  abrir?: (item: T) => void
}

/**
 * Lista compacta de casos, uma linha por caso. Em tela estreita as linhas viram blocos;
 * os papéis explícitos mantêm a leitura como tabela mesmo assim.
 */
export default function TabelaCasos<T>({ nome, colunas, itens, chave, linha = chave, classe, abrir }: Props<T>) {
  return (
    <div className="tabela-cartao">
      <table className={classe ? `tabela-casos ${classe}` : 'tabela-casos'} role="table" aria-label={nome}>
        <thead role="rowgroup">
          <tr role="row">
            {colunas.map((coluna) => (
              <th key={coluna.id} scope="col" role="columnheader" className={`col-${coluna.id}`}>
                {coluna.titulo}
              </th>
            ))}
          </tr>
        </thead>
        <tbody role="rowgroup">
          {itens.map((item) => (
            <tr
              key={linha(item)}
              role="row"
              className={abrir && 'linha-abre'}
              onClick={(e) => {
                // Aprovar, recusar e a explicação de um termo não abrem o caso.
                const alvo = (e.target as Element).closest('button, a')
                if (!alvo || alvo.classList.contains('abrir-caso')) abrir?.(item)
              }}
            >
              {colunas.map((coluna) =>
                coluna.id === 'codigo' ? (
                  <th key={coluna.id} scope="row" role="rowheader" className="col-codigo">
                    {coluna.celula(item)}
                    <Analisando pedido={chave(item)} />
                  </th>
                ) : (
                  <td key={coluna.id} role="cell" className={`col-${coluna.id}`}>
                    {coluna.celula(item)}
                  </td>
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
