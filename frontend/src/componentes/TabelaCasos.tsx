import type { MouseEvent, ReactNode } from 'react'

/** `id` vira a classe `col-<id>`, que dá a largura e o lugar de cada célula na tela estreita. */
export type Coluna<T> = {
  id: 'fila' | 'codigo' | 'acao' | 'porque' | 'ia' | 'dia' | 'decisao' | 'situacao' | 'passo' | 'leitura'
  titulo: ReactNode
  celula: (item: T) => ReactNode
}

type Props<T> = {
  nome: string
  colunas: Coluna<T>[]
  itens: T[]
  chave: (item: T) => string
  /** Arranjo próprio das células na tela estreita (classe em index.css). */
  classe?: string
  /** Clicar na linha (fora dos botões e links dela) abre o caso. O teclado usa o botão do código. */
  aoAbrir?: (item: T) => void
}

/** Ignora o clique que é de um botão ou link da linha, ou o fim de uma seleção de texto. */
function clicouNaLinha(e: MouseEvent, abrir: () => void) {
  if ((e.target as Element).closest('button, a')) return
  if (window.getSelection()?.toString()) return
  abrir()
}

/**
 * Lista compacta de casos, uma linha por caso. Em tela estreita as linhas viram blocos;
 * os papéis explícitos mantêm a leitura como tabela mesmo assim.
 */
export default function TabelaCasos<T>({ nome, colunas, itens, chave, classe, aoAbrir }: Props<T>) {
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
              key={chave(item)}
              role="row"
              className={aoAbrir ? 'linha-clicavel' : undefined}
              onClick={aoAbrir && ((e) => clicouNaLinha(e, () => aoAbrir(item)))}
            >
              {colunas.map((coluna) =>
                coluna.id === 'codigo' ? (
                  <th key={coluna.id} scope="row" role="rowheader" className="col-codigo">
                    {coluna.celula(item)}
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
