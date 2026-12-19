import { escolherTema, useTema } from '../tema.ts'

export default function BotaoTema() {
  const outro = useTema() === 'escuro' ? 'claro' : 'escuro'
  return (
    <button type="button" className="botao" onClick={() => escolherTema(outro)}>
      <span aria-hidden="true">{outro === 'escuro' ? '☾ ' : '☀ '}</span>
      Tema {outro}
    </button>
  )
}
