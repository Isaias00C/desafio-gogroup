import { Component, type ReactNode } from 'react'

/** Se uma parte da tela quebrar, o resto continua funcionando. */
export default class Protecao extends Component<{ children: ReactNode }, { quebrou: boolean }> {
  state = { quebrou: false }

  static getDerivedStateFromError() {
    return { quebrou: true }
  }

  render() {
    if (!this.state.quebrou) return this.props.children
    return (
      <div className="aviso" role="alert">
        <p>
          <strong>Esta parte da página falhou.</strong> Os dados chegaram em um formato inesperado.
        </p>
        <button type="button" className="botao" onClick={() => this.setState({ quebrou: false })}>
          Tentar de novo
        </button>
      </div>
    )
  }
}
