import type { ReactNode } from 'react'
import { numero } from '../formato.ts'

type Props = {
  pagina: number
  paginas: number
  irPara: (pagina: number) => void
  children?: ReactNode
}

export default function Paginacao({ pagina, paginas, irPara, children }: Props) {
  return (
    <nav className="paginacao" aria-label="Páginas da lista">
      <button type="button" className="botao" disabled={pagina <= 1} onClick={() => irPara(pagina - 1)}>
        Anterior
      </button>
      <span>
        Página {numero(pagina)} de {numero(paginas)}
      </span>
      <button type="button" className="botao" disabled={pagina >= paginas} onClick={() => irPara(pagina + 1)}>
        Próxima
      </button>
      {children}
    </nav>
  )
}
