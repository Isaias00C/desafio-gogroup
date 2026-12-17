import { useEffect, useState } from 'react'

type Status = 'verificando' | 'conectado' | 'fora do ar'

export default function App() {
  const [status, setStatus] = useState<Status>('verificando')

  useEffect(() => {
    fetch('/api/health')
      .then((resposta) => setStatus(resposta.ok ? 'conectado' : 'fora do ar'))
      .catch(() => setStatus('fora do ar'))
  }, [])

  return (
    <main>
      <h1>Exceções de pedidos</h1>
      <p>Backend: {status}</p>
    </main>
  )
}
