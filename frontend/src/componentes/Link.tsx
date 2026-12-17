import type { ReactNode } from 'react'
import { abrirUrl } from '../url.ts'

type Props = { href: string; className?: string; children: ReactNode }

/** Link para outra parte da página, sem recarregar. Abrir em nova aba continua funcionando. */
export default function Link({ href, className, children }: Props) {
  return (
    <a
      href={href}
      className={className}
      onClick={(e) => {
        if (e.ctrlKey || e.metaKey || e.shiftKey) return
        e.preventDefault()
        abrirUrl(href)
        // Outra seção começa do topo. Com âncora, quem abre a seção rola até ela.
        if (!href.includes('#')) window.scrollTo(0, 0)
      }}
    >
      {children}
    </a>
  )
}
