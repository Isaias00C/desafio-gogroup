import { useApi } from '../api.ts'
import type { DetalheExcecao } from '../tipos.ts'
import Consultado from './Consultado.tsx'
import { faixaDe } from './faixas.ts'
import Janela from './Janela.tsx'
import Link from './Link.tsx'
import MarcadorAtraso from './MarcadorAtraso.tsx'
import MensagemEnviada from './MensagemEnviada.tsx'
import type { Rotulo } from './rotulo.ts'

/** Detalhe aberto em "Em resolução". De propósito, sem nenhum valor em reais. */
export default function DetalheResolucao({ pedido, rotulo }: { pedido: string; rotulo: Rotulo }) {
  const consulta = useApi<DetalheExcecao>(`/api/excecoes/${encodeURIComponent(pedido)}`)
  return (
    <Janela pedido={pedido}>
      <Consultado consulta={consulta}>{(d) => <Conteudo d={d} rotulo={rotulo} />}</Consultado>
    </Janela>
  )
}

function Conteudo({ d, rotulo }: { d: DetalheExcecao; rotulo: Rotulo }) {
  // O envio é da decisão da regra, mesmo que o agente de IA tenha investigado depois.
  const acao = rotulo('decisao', d.investigacao?.decisao_regra ?? d.decisao)
  const campos = [
    ['Produto', d.produto],
    ['Marca', d.marca],
    ['Exceção', rotulo('tipo', d.tipo)],
    ['Situação', rotulo('status', d.status)],
    ['Transportadora', d.transportadora ?? 'Não informada'],
    ['Destino', `${d.cidade}/${d.uf}`],
  ]
  return (
    <>
      <p>
        <MarcadorAtraso faixa={faixaDe(d.dias_atraso)} dias={d.dias_atraso} />
      </p>
      {(d.envio || d.para_pessoa_motivo) && (
        <p>
          <strong>{d.envio ? 'Ação tomada' : 'Ação prevista'}:</strong> {acao}
        </p>
      )}
      {d.envio ? (
        <MensagemEnviada envio={d.envio} />
      ) : d.para_pessoa_motivo ? (
        <section className="envio-detalhe">
          <h3>Precisa de uma pessoa</h3>
          <p className="texto-ia">{d.para_pessoa_motivo}</p>
        </section>
      ) : (
        <p>
          Este pedido não está em resolução.{' '}
          <Link href={`?aba=excecoes&ver=todos&pedido=${encodeURIComponent(d.order_id)}`}>
            Abrir nas exceções
          </Link>
        </p>
      )}
      <dl className="ficha">
        {campos.map(([nome, valor]) => (
          <div key={nome}>
            <dt>{nome}</dt>
            <dd>{valor}</dd>
          </div>
        ))}
      </dl>
    </>
  )
}
