import { numero, percentual } from '../formato.ts'

type Parte = { rotulo: string; quantidade: number; cor: string; nota: string }

/** Uma parte só aparece como 100% se for mesmo o todo, e como 0% se for mesmo nada. */
function porcentagem(parte: number, total: number) {
  if (parte === 0 || parte === total) return percentual(parte === 0 ? 0 : 100)
  return percentual(Math.min(99.9, Math.max(0.1, (parte / total) * 100)))
}

/** Um todo dividido em poucas partes: a barra dá a proporção, a lista dá os números. */
export default function Divisao({ partes }: { partes: Parte[] }) {
  const total = partes.reduce((soma, p) => soma + p.quantidade, 0)
  return (
    <div className="divisao">
      <div className="divisao-barra" aria-hidden="true">
        {partes
          .filter((p) => p.quantidade > 0)
          .map((p) => (
            <span key={p.rotulo} style={{ background: p.cor, flexGrow: p.quantidade }} />
          ))}
      </div>
      <ul>
        {partes.map((p) => (
          <li key={p.rotulo}>
            <i style={{ background: p.cor }} />
            <div>
              {p.rotulo}
              <small>{p.nota}</small>
            </div>
            <div className="divisao-valor">
              <strong>{numero(p.quantidade)}</strong>
              <small>{porcentagem(p.quantidade, total)}</small>
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}
