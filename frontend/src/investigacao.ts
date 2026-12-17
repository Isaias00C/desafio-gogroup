import { useEffect, useState } from 'react'
import { atualizarDados, pedir, textoDoErro } from './api.ts'
import type { Investigacao } from './tipos.ts'

const LIMITE_MS = 120_000

// Fica fora do componente: fechar e reabrir o pedido não dispara uma segunda investigação.
const emAndamento = new Map<string, { inicio: number; promessa: Promise<Investigacao> }>()

function investigar(pedido: string) {
  const atual = emAndamento.get(pedido)
  if (atual) return atual
  const promessa = pedir<Investigacao>(`/api/excecoes/${encodeURIComponent(pedido)}/investigar`, {
    method: 'POST',
    signal: AbortSignal.timeout(LIMITE_MS),
  })
    .then((resultado) => {
      atualizarDados()
      return resultado
    })
    .finally(() => emAndamento.delete(pedido))
  const nova = { inicio: Date.now(), promessa }
  emAndamento.set(pedido, nova)
  return nova
}

type Estado = { inicio?: number; resultado?: Investigacao; erro?: string }

/** Aciona o agente para um pedido. `inicio` só existe enquanto ele trabalha. */
export function useInvestigacao(pedido: string) {
  const [estado, setEstado] = useState<Estado>(() => ({ inicio: emAndamento.get(pedido)?.inicio }))

  function ouvir(promessa: Promise<Investigacao>) {
    promessa.then(
      (resultado) => setEstado({ resultado }),
      (erro: unknown) => setEstado({ erro: textoDoErro(erro) }),
    )
  }

  // Pedido reaberto com o agente ainda trabalhando: volta a esperar a mesma resposta.
  useEffect(() => {
    const atual = emAndamento.get(pedido)
    if (atual) ouvir(atual.promessa)
  }, [pedido])

  function iniciar() {
    const { inicio, promessa } = investigar(pedido)
    setEstado({ inicio })
    ouvir(promessa)
  }

  return { ...estado, iniciar }
}
