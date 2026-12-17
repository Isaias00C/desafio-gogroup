import { useEffect, useState, useSyncExternalStore } from 'react'

export type Consulta<T> = {
  dados?: T
  erro?: string
  carregando: boolean
  tentarDeNovo: () => void
}

/** Erro com texto pronto para a tela. */
class ErroApi extends Error {}

const ERRO_GERAL = 'Não foi possível falar com o servidor. Verifique a conexão e tente de novo.'

export const textoDoErro = (erro: unknown) => (erro instanceof ErroApi ? erro.message : ERRO_GERAL)

export async function pedir<T>(caminho: string, opcoes?: RequestInit): Promise<T> {
  const resposta = await fetch(caminho, opcoes)
  const corpo = await resposta.json().catch(() => null)
  if (!resposta.ok || corpo === null) {
    throw new ErroApi(typeof corpo?.detail === 'string' ? corpo.detail : ERRO_GERAL)
  }
  return corpo as T
}

// Última resposta de cada endereço: ao voltar a uma aba, ela aparece na hora e é atualizada em seguida.
const ultimas = new Map<string, unknown>()
// Pedidos ainda sem resposta, para dois componentes não buscarem a mesma coisa ao mesmo tempo.
const emCurso = new Map<string, Promise<unknown>>()

let versao = 0
const ouvintes = new Set<() => void>()

function assinarVersao(avisar: () => void) {
  ouvintes.add(avisar)
  return () => void ouvintes.delete(avisar)
}

/** Os dados mudaram no servidor: busca de novo tudo o que está na tela. */
export function atualizarDados() {
  versao += 1
  ultimas.clear()
  for (const avisar of ouvintes) avisar()
}

function buscar<T>(caminho: string): Promise<T> {
  const versaoDoPedido = versao
  const chave = `${versao} ${caminho}`
  let promessa = emCurso.get(chave)
  if (!promessa) {
    promessa = pedir(caminho)
      .then((dados) => {
        if (versao === versaoDoPedido) ultimas.set(caminho, dados)
        return dados
      })
      .finally(() => emCurso.delete(chave))
    emCurso.set(chave, promessa)
  }
  return promessa as Promise<T>
}

/** Busca um endereço da API. Enquanto a próxima resposta não chega, `dados` mantém a anterior. */
export function useApi<T>(caminho: string): Consulta<T> {
  const versaoAtual = useSyncExternalStore(assinarVersao, () => versao)
  const [tentativa, setTentativa] = useState(0)
  const [resposta, setResposta] = useState<{ chave: string; dados?: T; erro?: string }>({ chave: '' })
  const chave = `${versaoAtual} ${tentativa} ${caminho}`

  useEffect(() => {
    let valida = true
    buscar<T>(caminho).then(
      (dados) => valida && setResposta({ chave, dados }),
      (erro: unknown) => valida && setResposta({ chave, erro: textoDoErro(erro) }),
    )
    return () => {
      valida = false
    }
  }, [caminho, chave])

  const carregando = resposta.chave !== chave
  return {
    dados: carregando ? ((ultimas.get(caminho) as T | undefined) ?? resposta.dados) : resposta.dados,
    erro: carregando ? undefined : resposta.erro,
    carregando,
    tentarDeNovo: () => setTentativa((n) => n + 1),
  }
}
