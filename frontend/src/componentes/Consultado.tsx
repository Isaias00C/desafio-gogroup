import type { ReactNode } from 'react'
import type { Consulta } from '../api.ts'

type Props<T> = {
  consulta: Consulta<T>
  /** Altura reservada enquanto carrega, para a página não pular. */
  altura?: string
  vazio?: (dados: T) => boolean
  children: (dados: T) => ReactNode
}

/** Mostra o estado certo de uma consulta: carregando, erro, vazio ou o conteúdo. */
export default function Consultado<T>({ consulta, altura = '16rem', vazio, children }: Props<T>) {
  const { dados, erro, carregando, tentarDeNovo } = consulta
  if (erro) {
    return (
      <div className="aviso" role="alert">
        <p>
          <strong>Não deu para carregar.</strong> {erro}
        </p>
        <button type="button" className="botao" onClick={tentarDeNovo}>
          Tentar de novo
        </button>
      </div>
    )
  }
  if (dados === undefined) {
    return (
      <div className="carregando" role="status" style={{ minHeight: altura }}>
        Carregando…
      </div>
    )
  }
  if (vazio?.(dados)) return <p className="aviso">Nenhum dado para mostrar.</p>
  return (
    <div className="carregado" aria-busy={carregando}>
      {children(dados)}
    </div>
  )
}
