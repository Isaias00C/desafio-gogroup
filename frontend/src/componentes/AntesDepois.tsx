import { numero, numeroDecimal } from '../formato.ts'
import type { Resumo } from '../tipos.ts'
import Link from './Link.tsx'

/** O que sobra para uma pessoa, com o antes quando o agente já reduziu a fila. */
export default function AntesDepois(regras: Resumo['automacao']) {
  // Enquanto muitos casos aguardam o agente, o número de agora pode passar o de antes: não há o que comparar.
  if (!regras.regras_ok || regras.precisam_de_pessoa >= regras.precisam_de_pessoa_antes) {
    return (
      <p>
        {!regras.regras_ok && 'Sem regras válidas, nada que gaste dinheiro sai sozinho. '}
        <strong>{numero(regras.precisam_de_pessoa)}</strong> casos estão na fila do time, contando os que aguardam o
        agente, o que dá <strong>{numeroDecimal(regras.dias_de_trabalho)} dias</strong> de trabalho do time.{' '}
        <Link href="?aba=liberados">Ver o detalhe</Link>
      </p>
    )
  }
  return (
    <p>
      Com o agente, os casos que precisam de uma pessoa vão de{' '}
      <strong>{numero(regras.precisam_de_pessoa_antes)}</strong> para{' '}
      <strong>{numero(regras.precisam_de_pessoa)}</strong>, e o trabalho do time de{' '}
      <strong>{numeroDecimal(regras.dias_de_trabalho_antes)}</strong> para{' '}
      <strong>{numeroDecimal(regras.dias_de_trabalho)} dias</strong>.{' '}
      <Link href="?aba=liberados">Ver o que a IA faz sem aprovação</Link>
    </p>
  )
}
