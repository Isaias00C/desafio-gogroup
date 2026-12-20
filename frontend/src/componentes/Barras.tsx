import { useState, type CSSProperties } from 'react'
import Dica, { type Posicao } from './Dica.tsx'

type Linha = {
  id: string
  rotulo: string
  valor: number
  /** Cor própria da barra. */
  cor?: string
}

type Props = {
  linhas: Linha[]
  formatar: (n: number) => string
  /** O que o valor mede, para a dica que aparece ao passar o ponteiro. */
  medida: string
  cor?: string
}

/** Barras horizontais a partir do zero, com o valor na ponta. Valores negativos vão para a esquerda. */
export default function Barras({ linhas, formatar, medida, cor = 'var(--quantidade)' }: Props) {
  const [ativa, setAtiva] = useState<{ linha: Linha; em: Posicao } | null>(null)
  const valores = linhas.map((l) => l.valor)
  const menor = Math.min(0, ...valores)
  const extensao = Math.max(0, ...valores) - menor || 1

  return (
    <div
      className={menor < 0 ? 'barras barras-negativas' : 'barras'}
      style={{ '--zero': -menor / extensao } as CSSProperties}
    >
      <ul onPointerLeave={() => setAtiva(null)}>
        {linhas.map((linha) => (
          <li key={linha.id} onPointerMove={(e) => setAtiva({ linha, em: { x: e.clientX, y: e.clientY } })}>
            <div>{linha.rotulo}</div>
            <div className="barras-area">
              <div
                className={linha.valor < 0 ? 'barra-linha barra-negativa' : 'barra-linha'}
                style={{ '--parte': Math.abs(linha.valor) / extensao } as CSSProperties}
              >
                {linha.valor !== 0 && <span className="barra" style={{ background: linha.cor ?? cor }} />}
                <span className="barra-valor">{formatar(linha.valor)}</span>
              </div>
            </div>
          </li>
        ))}
      </ul>
      {ativa && (
        <Dica
          em={ativa.em}
          titulo={ativa.linha.rotulo}
          linhas={[{ rotulo: medida, valor: formatar(ativa.linha.valor), cor: ativa.linha.cor ?? cor }]}
        />
      )}
    </div>
  )
}
