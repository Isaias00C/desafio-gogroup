import type { ComponentType } from 'react'
import Causas from './Causas.tsx'
import Decisoes from './Decisoes.tsx'
import Excecoes from './Excecoes.tsx'
import Impacto from './Impacto.tsx'

type Aba = { id: string; rotulo: string; Conteudo: ComponentType }

// Para incluir, trocar ou remover uma aba, mexa só aqui. A primeira é a que abre por padrão.
export const ABAS: Aba[] = [
  { id: 'excecoes', rotulo: 'Exceções', Conteudo: Excecoes },
  { id: 'decisoes', rotulo: 'Decisões', Conteudo: Decisoes },
  { id: 'impacto', rotulo: 'Impacto', Conteudo: Impacto },
  { id: 'causas', rotulo: 'Causas', Conteudo: Causas },
]
