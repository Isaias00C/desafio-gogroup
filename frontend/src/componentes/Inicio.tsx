import { ABAS, PERFIS, primeiraAba, type PerfilId } from '../abas/lista.ts'
import { juntar, useApi } from '../api.ts'
import { dinheiroCurto, numero, plural } from '../formato.ts'
import { useLiberadosHoje } from '../liberadosHoje.ts'
import type { Pendencias, Resumo } from '../tipos.ts'
import AntesDepois from './AntesDepois.tsx'
import Consultado from './Consultado.tsx'
import FaixaNumeros from './FaixaNumeros.tsx'
import FeitoPelaIa from './FeitoPelaIa.tsx'
import Link from './Link.tsx'
import Termo from './Termo.tsx'

const ABRIR: Record<PerfilId, string> = { operador: 'Abrir como operador', gestao: 'Abrir como gestão' }

/** Primeira tela: os números do dia e a escolha do que ver. Sem senha e sem bloqueio. */
export default function Inicio() {
  const resumo = useApi<Resumo>('/api/resumo')
  // Só o total interessa aqui.
  const pendencias = useApi<Pendencias>('/api/pendencias?por_pagina=1')
  const liberados = useLiberadosHoje()
  return (
    <div className="tela">
      <Consultado
        consulta={juntar(resumo, pendencias)}
        altura="5.5rem"
        vazio={([d]) => d.total_excecoes === 0}
      >
        {([dados, hoje]) => (
          <FaixaNumeros
            itens={[
              { id: 'abertas', rotulo: 'Exceções abertas', valor: numero(dados.total_excecoes) },
              {
                id: 'risco',
                rotulo: (
                  <>
                    Em risco
                    <Termo id="valorEmRisco" />
                  </>
                ),
                valor: dinheiroCurto(dados.valor_em_risco),
              },
              { id: 'hoje', rotulo: 'Para uma pessoa tratar hoje', valor: plural(hoje.total, 'caso', 'casos') },
              {
                id: 'resolvidas',
                rotulo: (
                  <>
                    Decididas pela IA, sem uma pessoa
                    <Termo id="automacao" />
                  </>
                ),
                classe: 'texto-feito',
                valor: (
                  <>
                    {numero(dados.total_excecoes - dados.automacao.precisam_de_pessoa)} <small>(simulação)</small>
                  </>
                ),
              },
              {
                id: 'envios',
                rotulo: 'Mensagens da IA hoje',
                valor: (
                  <>
                    {plural(dados.envio_automatico.enviados, 'mensagem', 'mensagens')}{' '}
                    <small>
                      (simulação)
                      <Termo id="envioSimulado" />
                    </small>
                  </>
                ),
              },
              {
                id: 'ia',
                rotulo: (
                  <>
                    Reenvios, refações e reembolsos da IA hoje
                    <Termo id="execucao" />
                  </>
                ),
                valor: (
                  <>
                    <FeitoPelaIa consulta={liberados} /> <small>(simulação)</small>
                  </>
                ),
              },
            ]}
          />
        )}
      </Consultado>
      {liberados.erro && <Consultado consulta={liberados}>{() => null}</Consultado>}
      {resumo.dados && <AntesDepois {...resumo.dados.automacao} />}
      <h2 className="titulo-escolha">Como você quer ver os pedidos?</h2>
      <ul className="escolhas">
        {PERFIS.map((perfil) => (
          <li key={perfil.id}>
            <h3>{perfil.rotulo}</h3>
            <p>
              {perfil.texto}
              <small>
                {ABAS.filter((aba) => aba.perfil === perfil.id)
                  .map((aba) => aba.rotulo)
                  .join(' · ')}
              </small>
            </p>
            <Link className="botao botao-principal" href={`?aba=${primeiraAba(perfil.id).id}`}>
              {ABRIR[perfil.id]}
            </Link>
          </li>
        ))}
      </ul>
      <p className="nota">Não é um login. Dá para trocar a qualquer momento, pelo topo da página.</p>
    </div>
  )
}
