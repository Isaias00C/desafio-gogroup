import type { ComponentType } from 'react'
import AcompanhamentoAgente from './AcompanhamentoAgente.tsx'
import BriefingGestao from './BriefingGestao.tsx'
import Causas from './Causas.tsx'
import Decisoes from './Decisoes.tsx'
import IaFez from './IaFez.tsx'
import Impacto from './Impacto.tsx'
import MeuDia from './MeuDia.tsx'
import SemAprovacao from './SemAprovacao.tsx'
import VisaoGeral from './VisaoGeral.tsx'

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
  { id: 'acompanhamento', rotulo: 'Acompanhamento', perfil: 'gestao', Conteudo: AcompanhamentoAgente },
  { id: 'liberados', rotulo: 'Automático', perfil: 'gestao', Conteudo: SemAprovacao },
  { id: 'visao', rotulo: 'Visão geral', perfil: 'gestao', Conteudo: VisaoGeral },
  { id: 'decisoes', rotulo: 'Decisões', perfil: 'gestao', Conteudo: Decisoes },
  { id: 'impacto', rotulo: 'Impacto', perfil: 'gestao', Conteudo: Impacto },
  { id: 'causas', rotulo: 'Causas', perfil: 'gestao', Conteudo: Causas },
]

/** Abas que deixaram de existir. Os links antigos caem em "Exceções em aberto". */
export const ABAS_ANTIGAS = ['excecoes', 'resolucao']

export const primeiraAba = (perfil: PerfilId) => ABAS.find((aba) => aba.perfil === perfil)!
