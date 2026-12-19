import { numero, numeroDecimal } from '../formato.ts'
import type { Resumo } from '../tipos.ts'
import Link from './Link.tsx'

/** O antes e o depois das regras numa frase, com o caminho para o detalhe. */
export default function AntesDepois(regras: Resumo['automacao']) {
  if (!regras.regras_ok) {
    return (
      <p>
        Sem regras válidas, <strong>{numero(regras.precisam_de_pessoa)}</strong> casos precisam de uma pessoa, o
        que dá <strong>{numeroDecimal(regras.dias_de_trabalho)} dias</strong> de trabalho do time.{' '}
        <Link href="?aba=liberados">Ver o detalhe</Link>
      </p>
    )
  }
  return (
    <p>
      Com as regras do agente, os casos que precisam de uma pessoa vão de{' '}
      <strong>{numero(regras.precisam_de_pessoa_antes)}</strong> para{' '}
      <strong>{numero(regras.precisam_de_pessoa)}</strong>, e o trabalho do time de{' '}
      <strong>{numeroDecimal(regras.dias_de_trabalho_antes)}</strong> para{' '}
      <strong>{numeroDecimal(regras.dias_de_trabalho)} dias</strong>.{' '}
      <Link href="?aba=liberados">Ver o que sai automaticamente</Link>
    </p>
  )
}
