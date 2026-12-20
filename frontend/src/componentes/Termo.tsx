import { useEffect, useId, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { GLOSSARIO, type TermoId } from '../glossario.ts'

const MARGEM = 8

/**
 * Marcador "!" que explica um termo. Abre com o ponteiro, o foco ou o toque; fecha com Esc ou
 * tocando fora. A caixa usa o `popover` do navegador, que fica por cima de tudo, até das janelas.
 */
export default function Termo({ id }: { id: TermoId }) {
  const { nome, texto } = GLOSSARIO[id]
  const caixaId = useId()
  const botao = useRef<HTMLButtonElement>(null)
  const caixa = useRef<HTMLSpanElement>(null)
  // Aberta por clique ou toque: continua quando o ponteiro sai.
  const fixada = useRef(false)
  const saida = useRef<number>(undefined)
  const [aberta, setAberta] = useState(false)

  const estaAberta = () => caixa.current?.matches(':popover-open') ?? false

  /** Abaixo do marcador, ou acima se não couber, sem sair da tela. */
  function posicionar() {
    const el = caixa.current
    const marcador = botao.current?.getBoundingClientRect()
    if (!el || !marcador) return
    const largura = document.documentElement.clientWidth
    const centro = marcador.left + marcador.width / 2 - el.offsetWidth / 2
    const abaixo = marcador.bottom + MARGEM
    const cabe = abaixo + el.offsetHeight + MARGEM <= window.innerHeight
    el.style.left = `${Math.max(MARGEM, Math.min(centro, largura - el.offsetWidth - MARGEM))}px`
    el.style.top = `${cabe ? abaixo : Math.max(MARGEM, marcador.top - el.offsetHeight - MARGEM)}px`
  }

  function abrir() {
    clearTimeout(saida.current)
    if (estaAberta()) return
    caixa.current?.showPopover()
    posicionar()
  }

  function fechar() {
    clearTimeout(saida.current)
    fixada.current = false
    if (estaAberta()) caixa.current?.hidePopover()
  }

  const entrou = (e: PointerEvent) => e.pointerType === 'mouse' && abrir()

  function saiu(e: PointerEvent) {
    if (e.pointerType !== 'mouse' || fixada.current) return
    // Um instante para o ponteiro chegar até a caixa.
    saida.current = window.setTimeout(fechar, 200)
  }

  function teclado(e: KeyboardEvent) {
    if (e.key !== 'Escape' || !estaAberta()) return
    // O Esc fecha só a explicação, não a janela em volta dela.
    e.preventDefault()
    e.stopPropagation()
    fechar()
  }

  useEffect(() => () => clearTimeout(saida.current), [])

  useEffect(() => {
    if (!aberta) return
    window.addEventListener('scroll', posicionar, true)
    window.addEventListener('resize', posicionar)
    return () => {
      window.removeEventListener('scroll', posicionar, true)
      window.removeEventListener('resize', posicionar)
    }
  })

  return (
    <span className="termo">
      <button
        ref={botao}
        type="button"
        className="termo-botao"
        aria-label={`O que é: ${nome}`}
        aria-describedby={caixaId}
        // Sem isto, o navegador fecharia a caixa antes de o clique no próprio marcador chegar.
        popoverTarget={caixaId}
        onClick={(e) => {
          e.preventDefault()
          e.stopPropagation()
          if (fixada.current) return fechar()
          abrir()
          fixada.current = true
        }}
        onFocus={abrir}
        onBlur={fechar}
        onKeyDown={teclado}
        onPointerEnter={entrou}
        onPointerLeave={saiu}
      >
        !
      </button>
      <span
        ref={caixa}
        id={caixaId}
        popover="auto"
        role="tooltip"
        className="termo-caixa"
        onToggle={(e) => {
          const abriu = e.newState === 'open'
          if (!abriu) fixada.current = false
          setAberta(abriu)
        }}
        // Tocar na explicação não tira o foco do marcador, o que a fecharia.
        onMouseDown={(e) => e.preventDefault()}
        onClick={(e) => e.stopPropagation()}
        onPointerEnter={entrou}
        onPointerLeave={saiu}
      >
        <strong>{nome}</strong> {texto}
      </span>
    </span>
  )
}
