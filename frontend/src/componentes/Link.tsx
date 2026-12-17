import type { ReactNode } from 'react'
import { abrirUrl } from '../url.ts'

/** Link para outra parte da página, sem recarregar. Abrir em nova aba continua funcionando. */
export default function Link({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a
      href={href}
      onClick={(e) => {
        if (e.ctrlKey || e.metaKey || e.shiftKey) return
        e.preventDefault()
        abrirUrl(href)
      }}
    >
      {children}
    </a>
  )
}
