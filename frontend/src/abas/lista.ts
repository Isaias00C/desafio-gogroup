import type { ComponentType } from 'react'
import AcompanhamentoAgente from './AcompanhamentoAgente.tsx'
import BriefingGestao from './BriefingGestao.tsx'
import Causas from './Causas.tsx'
import Decisoes from './Decisoes.tsx'
import Impacto from './Impacto.tsx'
import MeuDia from './MeuDia.tsx'
import SemAprovacao from './SemAprovacao.tsx'
import VisaoGeral from './VisaoGeral.tsx'

export type PerfilId = 'operador' | 'gestao'

// Perfil não é login: só escolhe quais abas aparecem.
export const PERFIS: { id: PerfilId; rotulo: string; texto: string }[] = [
  { id: 'operador', rotulo: 'Operador', texto: 'O que depende de você hoje e o que o agente já está cuidando.' },
  { id: 'gestao', rotulo: 'Gestão', texto: 'Como a operação está e o que mudar.' },
]

type Aba = { id: string; rotulo: string; perfil: PerfilId; Conteudo: ComponentType }

// Para incluir, trocar ou remover uma aba, mexa só aqui. A primeira de cada perfil é a que abre nele.
export const ABAS: Aba[] = [
  { id: 'dia', rotulo: 'Meu dia', perfil: 'operador', Conteudo: MeuDia },
  { id: 'briefing', rotulo: 'Briefing', perfil: 'gestao', Conteudo: BriefingGestao },
  { id: 'acompanhamento', rotulo: 'Acompanhamento', perfil: 'gestao', Conteudo: AcompanhamentoAgente },
  { id: 'liberados', rotulo: 'Automático', perfil: 'gestao', Conteudo: SemAprovacao },
  { id: 'visao', rotulo: 'Visão geral', perfil: 'gestao', Conteudo: VisaoGeral },
  { id: 'decisoes', rotulo: 'Decisões', perfil: 'gestao', Conteudo: Decisoes },
  { id: 'impacto', rotulo: 'Impacto', perfil: 'gestao', Conteudo: Impacto },
  { id: 'causas', rotulo: 'Causas', perfil: 'gestao', Conteudo: Causas },
]

/** Abas que deixaram de existir. Os links antigos caem no "Meu dia". */
export const ABAS_ANTIGAS = ['excecoes', 'resolucao']

export const primeiraAba = (perfil: PerfilId) => ABAS.find((aba) => aba.perfil === perfil)!
