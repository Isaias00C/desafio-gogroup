import { useApi } from '../api.ts'
import type { Saude } from '../tipos.ts'

/** Sem regras válidas, nada que gaste dinheiro sai sozinho. O aviso vale em qualquer tela. */
export default function AvisoRegras() {
  // Se a própria consulta falhar, quem mostra o erro são as partes da tela que dependem da API.
  const { dados } = useApi<Saude>('/api/health')
  if (dados?.regras !== 'invalidas') return null
  return (
    <div className="alerta aviso-regras" role="alert">
      <p>
        <strong>Nada que gaste dinheiro está saindo sozinho.</strong> As regras de automação não puderam ser lidas.
      </p>
      {dados.aviso && <p className="texto-livre">{dados.aviso}</p>}
    </div>
  )
}
