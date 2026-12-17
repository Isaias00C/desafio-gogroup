import type { ComponentType } from 'react'
import Causas from './Causas.tsx'
import Decisoes from './Decisoes.tsx'
import EmResolucao from './EmResolucao.tsx'
import Excecoes from './Excecoes.tsx'
import Impacto from './Impacto.tsx'
import VisaoGeral from './VisaoGeral.tsx'

type Aba = { id: string; rotulo: string; Conteudo: ComponentType }

// Para incluir, trocar ou remover uma aba, mexa só aqui. A primeira é a que abre por padrão.
export const ABAS: Aba[] = [
  { id: 'visao', rotulo: 'Visão geral', Conteudo: VisaoGeral },
  { id: 'excecoes', rotulo: 'Exceções', Conteudo: Excecoes },
  { id: 'resolucao', rotulo: 'Em resolução', Conteudo: EmResolucao },
  { id: 'decisoes', rotulo: 'Decisões', Conteudo: Decisoes },
  { id: 'impacto', rotulo: 'Impacto', Conteudo: Impacto },
  { id: 'causas', rotulo: 'Causas', Conteudo: Causas },
]
