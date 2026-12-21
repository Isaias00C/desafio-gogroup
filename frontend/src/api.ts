import { useEffect, useRef, useState } from 'react'
import { useRevisaoDasAnalises } from './andamento.ts'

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
/** A revisão das análises que os pedidos em curso refletem. */
let revisaoBuscada = 0

function buscar<T>(caminho: string): Promise<T> {
  let promessa = emCurso.get(caminho)
  if (!promessa) {
    const nova: Promise<unknown> = pedir(caminho)
      .then((dados) => {
        // Uma resposta pedida antes de uma análise terminar não passa por cima da mais nova.
        if (emCurso.get(caminho) === nova) ultimas.set(caminho, dados)
        return dados
      })
      .finally(() => {
        if (emCurso.get(caminho) === nova) emCurso.delete(caminho)
      })
    promessa = nova
    emCurso.set(caminho, nova)
  }
  return promessa as Promise<T>
}

/** Busca um endereço da API. Enquanto a próxima resposta não chega, `dados` mantém a anterior. */
export function useApi<T>(caminho: string): Consulta<T> {
  const [tentativa, setTentativa] = useState(0)
  const [resposta, setResposta] = useState<{ chave: string; dados?: T; erro?: string; status?: number }>({ chave: '' })
  const chave = `${tentativa} ${caminho}`
  const revisao = useRevisaoDasAnalises()
  const revisaoAnterior = useRef(revisao)

  useEffect(() => {
    let valida = true
    if (revisaoBuscada !== revisao) {
      revisaoBuscada = revisao
      emCurso.clear()
    }
    // Atualização por análise terminada: a chave não muda, então a tela não volta a "carregando".
    const silenciosa = revisaoAnterior.current !== revisao
    revisaoAnterior.current = revisao
    buscar<T>(caminho).then(
      (dados) => valida && setResposta({ chave, dados }),
      (erro: unknown) => {
        if (!valida) return
        const status = statusDoErro(erro)
        setResposta((antes) =>
          // Se a atualização silenciosa falha, fica o que já estava na tela. 404 é caso que saiu.
          silenciosa && status !== 404 && antes.chave === chave && antes.dados !== undefined
            ? antes
            : { chave, erro: textoDoErro(erro), status },
        )
      },
    )
    return () => {
      valida = false
    }
  }, [caminho, chave, revisao])

  const carregando = resposta.chave !== chave
  return {
    dados: carregando ? ((ultimas.get(caminho) as T | undefined) ?? resposta.dados) : resposta.dados,
    erro: carregando ? undefined : resposta.erro,
    status: carregando ? undefined : resposta.status,
    carregando,
    tentarDeNovo: () => setTentativa((n) => n + 1),
  }
}

/** As consultas que falharam, num aviso só: um texto e um "tentar de novo" para todas. Nula se nenhuma falhou. */
export function falhaUnica(consultas: Consulta<unknown>[]): Consulta<unknown> | null {
  const falhas = consultas.filter((c) => c.erro)
  if (falhas.length === 0) return null
  return {
    erro: [...new Set(falhas.map((c) => c.erro))].join(' '),
    carregando: false,
    tentarDeNovo: () => falhas.forEach((c) => c.tentarDeNovo()),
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
