import type { ComponentType } from 'react'
import BriefingGestao from './BriefingGestao.tsx'
import Causas from './Causas.tsx'
import Decisoes from './Decisoes.tsx'
import IaFez from './IaFez.tsx'
import MeuDia from './MeuDia.tsx'
import Politica from './Politica.tsx'
import Resultados from './Resultados.tsx'

export type PerfilId = 'operador' | 'gestao'

// Perfil não é login: só escolhe quais abas aparecem.
export const PERFIS: { id: PerfilId; rotulo: string; texto: string }[] = [
  { id: 'operador', rotulo: 'Operador', texto: 'As exceções em aberto e as já tratadas.' },
  { id: 'gestao', rotulo: 'Gestão', texto: 'Como a operação está e o que mudar.' },
]

type Aba = { id: string; rotulo: string; perfil: PerfilId; Conteudo: ComponentType }

// Para incluir, trocar ou remover uma aba, mexa só aqui. A primeira de cada perfil é a que abre nele.
export const ABAS: Aba[] = [
  { id: 'dia', rotulo: 'Exceções em aberto', perfil: 'operador', Conteudo: MeuDia },
  { id: 'ia', rotulo: 'Exceções tratadas', perfil: 'operador', Conteudo: IaFez },
  { id: 'briefing', rotulo: 'Briefing', perfil: 'gestao', Conteudo: BriefingGestao },
  { id: 'politica', rotulo: 'Política da IA', perfil: 'gestao', Conteudo: Politica },
  { id: 'resultados', rotulo: 'Resultados', perfil: 'gestao', Conteudo: Resultados },
  { id: 'decisoes', rotulo: 'Decisões', perfil: 'gestao', Conteudo: Decisoes },
  { id: 'causas', rotulo: 'Causas de exceção', perfil: 'gestao', Conteudo: Causas },
]

/** Abas que viraram "Resultados". */
export const ABAS_EM_RESULTADOS = ['acompanhamento', 'liberados', 'visao', 'impacto']

/** Abas que deixaram de existir. Os links antigos caem em "Exceções em aberto". */
export const ABAS_ANTIGAS = ['excecoes', 'resolucao']

export const primeiraAba = (perfil: PerfilId) => ABAS.find((aba) => aba.perfil === perfil)!
