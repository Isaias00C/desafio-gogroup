import { useEffect, useState } from 'react'

export type Consulta<T> = {
  dados?: T
  erro?: string
  /** Código HTTP do erro, quando o servidor respondeu. */
  status?: number
  carregando: boolean
  tentarDeNovo: () => void
}

/** Erro com texto pronto para a tela. */
class ErroApi extends Error {
  status?: number

  constructor(mensagem: string, status?: number) {
    super(mensagem)
    this.status = status
  }
}

const ERRO_GERAL = 'Não foi possível falar com o servidor. Verifique a conexão e tente de novo.'

const textoDoErro = (erro: unknown) => (erro instanceof ErroApi ? erro.message : ERRO_GERAL)
const statusDoErro = (erro: unknown) => (erro instanceof ErroApi ? erro.status : undefined)

async function pedir<T>(caminho: string): Promise<T> {
  const resposta = await fetch(caminho)
  const corpo = await resposta.json().catch(() => null)
  if (!resposta.ok || corpo === null) {
    throw new ErroApi(typeof corpo?.detail === 'string' ? corpo.detail : ERRO_GERAL, resposta.status)
  }
  return corpo as T
}

// Última resposta de cada endereço: ao voltar a uma aba, ela aparece na hora e é atualizada em seguida.
const ultimas = new Map<string, unknown>()
// Pedidos ainda sem resposta, para dois componentes não buscarem a mesma coisa ao mesmo tempo.
const emCurso = new Map<string, Promise<unknown>>()

function buscar<T>(caminho: string): Promise<T> {
  let promessa = emCurso.get(caminho)
  if (!promessa) {
    promessa = pedir(caminho)
      .then((dados) => {
        ultimas.set(caminho, dados)
        return dados
      })
      .finally(() => emCurso.delete(caminho))
    emCurso.set(caminho, promessa)
  }
  return promessa as Promise<T>
}

/** Busca um endereço da API. Enquanto a próxima resposta não chega, `dados` mantém a anterior. */
export function useApi<T>(caminho: string): Consulta<T> {
  const [tentativa, setTentativa] = useState(0)
  const [resposta, setResposta] = useState<{ chave: string; dados?: T; erro?: string; status?: number }>({ chave: '' })
  const chave = `${tentativa} ${caminho}`

  useEffect(() => {
    let valida = true
    buscar<T>(caminho).then(
      (dados) => valida && setResposta({ chave, dados }),
      (erro: unknown) => valida && setResposta({ chave, erro: textoDoErro(erro), status: statusDoErro(erro) }),
    )
    return () => {
      valida = false
    }
  }, [caminho, chave])

  const carregando = resposta.chave !== chave
  return {
    dados: carregando ? ((ultimas.get(caminho) as T | undefined) ?? resposta.dados) : resposta.dados,
    erro: carregando ? undefined : resposta.erro,
    status: carregando ? undefined : resposta.status,
    carregando,
    tentarDeNovo: () => setTentativa((n) => n + 1),
  }
}

/** Duas consultas de uma mesma parte da tela: um só carregando, um só erro e um só "tentar de novo". */
export function juntar<A, B>(a: Consulta<A>, b: Consulta<B>): Consulta<[A, B]> {
  return {
    dados: a.dados !== undefined && b.dados !== undefined ? [a.dados, b.dados] : undefined,
    erro: a.erro ?? b.erro,
    carregando: a.carregando || b.carregando,
    tentarDeNovo: () => {
      if (a.erro) a.tentarDeNovo()
      if (b.erro) b.tentarDeNovo()
    },
  }
}
