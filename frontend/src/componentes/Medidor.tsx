import { dinheiroInteiro } from '../formato.ts'

/** Quanto do teto do dia foi usado. O valor vai escrito ao lado da barra. */
export default function Medidor({ gasto, teto }: { gasto: number; teto: number }) {
  return (
    <span className="com-barra">
      {teto > 0 && (
        <span className="trilho" aria-hidden="true">
          <span style={{ width: `${Math.min(100, (gasto / teto) * 100)}%` }} />
        </span>
      )}
      <span>{dinheiroInteiro(gasto)}</span>
    </span>
  )
}
