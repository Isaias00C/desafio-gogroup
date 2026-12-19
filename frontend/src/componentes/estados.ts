import type { EstadoCaso } from '../tipos.ts'

// Estados de um caso acompanhado. A ordem é a do empilhamento, e as cores seguem a paleta validada.
export const ESTADOS: { campo: EstadoCaso; rotulo: string; cor: string }[] = [
  { campo: 'encerrado', rotulo: 'Encerrado', cor: 'var(--recuperavel)' },
  { campo: 'aguardando_resposta', rotulo: 'Aguardando resposta', cor: 'var(--risco)' },
  { campo: 'aguardando_entrega', rotulo: 'Aguardando entrega', cor: 'var(--quantidade)' },
  { campo: 'aguardando_teto', rotulo: 'Aguardando o teto do dia', cor: 'var(--teto)' },
  { campo: 'aguardando_aprovacao', rotulo: 'Aguardando aprovação', cor: 'var(--atencao)' },
  { campo: 'com_pessoa', rotulo: 'Com uma pessoa', cor: 'var(--magenta)' },
]
