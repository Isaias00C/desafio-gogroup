import { numero } from '../formato.ts'

type Props = {
  pagina: number
  porPagina: number
  total: number
  irPara: (pagina: number) => void
  nome?: string
}

export default function Paginacao({ pagina, porPagina, total, irPara, nome = 'Páginas da lista' }: Props) {
  if (total === 0) return null
  const de = (pagina - 1) * porPagina + 1
  const ate = Math.min(total, pagina * porPagina)
  return (
    <nav className="paginacao" aria-label={nome}>
      <span aria-live="polite">
        {numero(de)} a {numero(ate)} de {numero(total)}
      </span>
      <button type="button" className="botao" disabled={pagina <= 1} onClick={() => irPara(pagina - 1)}>
        Anterior
      </button>
      <button type="button" className="botao" disabled={ate >= total} onClick={() => irPara(pagina + 1)}>
        Próxima
      </button>
    </nav>
  )
}
