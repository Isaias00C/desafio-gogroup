import type { ReactNode } from 'react'

export type ColunaTabela<T> = {
  id: string
  /** Na tela estreita, vira o rótulo ao lado do valor. */
  titulo: string
  celula: (item: T) => ReactNode
  numerica?: boolean
  /** Texto longo: na tela estreita, o rótulo fica em cima. */
  longa?: boolean
  /** Valor da coluna na linha de total. Basta uma coluna ter para a linha aparecer. */
  total?: ReactNode
}

type Props<T> = { nome: string; colunas: ColunaTabela<T>[]; itens: T[]; chave: (item: T) => string }

/**
 * Tabela de dados com o nome de cada linha na primeira coluna. Quando falta largura, cada linha vira
 * um bloco; os papéis explícitos mantêm a leitura como tabela mesmo assim.
 */
export default function Tabela<T>({ nome, colunas, itens, chave }: Props<T>) {
  const [primeira, ...resto] = colunas
  return (
    <div className="tabela-dados">
      <table role="table" aria-label={nome}>
        <thead role="rowgroup">
          <tr role="row">
            {colunas.map((c) => (
              <th key={c.id} scope="col" role="columnheader" className={c.numerica ? 'numerica' : undefined}>
                {c.titulo}
              </th>
            ))}
          </tr>
        </thead>
        <tbody role="rowgroup">
          {itens.map((item) => (
            <tr key={chave(item)} role="row">
              <th scope="row" role="rowheader">
                {primeira.celula(item)}
              </th>
              {resto.map((c) => (
                <td key={c.id} role="cell" data-rotulo={c.titulo} className={classe(c)}>
                  {c.celula(item)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
        {colunas.some((c) => c.total !== undefined) && (
          <tfoot role="rowgroup">
            <tr role="row">
              <th scope="row" role="rowheader">
                Total
              </th>
              {resto.map((c) => (
                <td key={c.id} role="cell" data-rotulo={c.titulo} className={classe(c)}>
                  {c.total}
                </td>
              ))}
            </tr>
          </tfoot>
        )}
      </table>
    </div>
  )
}

const classe = <T,>(c: ColunaTabela<T>) => (c.numerica ? 'numerica' : c.longa ? 'longa' : undefined)
