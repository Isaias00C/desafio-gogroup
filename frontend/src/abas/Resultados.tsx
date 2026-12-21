import { useApi } from "../api.ts";
import BarrasComparadas from "../componentes/BarrasComparadas.tsx";
import Consultado from "../componentes/Consultado.tsx";
import CurvaAcumulada from "../componentes/CurvaAcumulada.tsx";
import FaixaNumeros from "../componentes/FaixaNumeros.tsx";
import Pilulas from "../componentes/Pilulas.tsx";
import Tabela from "../componentes/Tabela.tsx";
import {
	dinheiroComSinal,
	dinheiroCurto,
	dinheiroInteiro,
	numero,
	numeroDecimal,
	plural,
	porcentagem,
} from "../formato.ts";
import type { Corrida, Limites, Premissas } from "../tipos.ts";
import { mudarUrl, useParametros } from "../url.ts";

/** A corrida até zerar a fila: a ordem de chegada contra o agente de IA mais o time. */
export default function Resultados() {
	const consulta = useApi<Corrida>("/api/corrida");
	return (
		<div className="tela">
			<h2 className="titulo-dia">Resultados</h2>
			<Consultado
				consulta={consulta}
				altura="40rem"
				vazio={(d) => d.casos === 0}
			>
				{(dados) => <Painel corrida={dados} />}
			</Consultado>
			<LimitesDeGasto />
			<ListaDePremissas />
		</div>
	);
}

function Painel({ corrida }: { corrida: Corrida }) {
	const restantes = useParametros().get("medida") === "fila";
	const { dias, casos, total, encerrados, analisados } = corrida;
	const campo = restantes ? "restam" : "recuperado";
	const [primeiro, ultimo] = [dias[0], dias.at(-1)!];
	const { chegada, agente } = corrida.lados;
	const economia = corrida.dias_chegada - corrida.dias_agente;

	return (
		<div className="pilha">
			<FaixaNumeros
				dupla
				itens={[
					{
						id: "dia1",
						rotulo: "Ganho até o dia 1",
						valor: dinheiroComSinal(
							primeiro.agente.recuperado - primeiro.chegada.recuperado,
						),
						nota: `${dinheiroInteiro(primeiro.agente.recuperado)} contra ${dinheiroInteiro(primeiro.chegada.recuperado)}`,
					},
					{
						id: "dias",
						rotulo: "Dias para zerar a fila",
						valor: `${numero(corrida.dias_agente)} contra ${numero(corrida.dias_chegada)}`,
						nota:
							economia > 0
								? `${plural(economia, "dia", "dias")} a menos`
								: undefined,
					},
					{
						id: "perdido",
						rotulo: "Perda esperada pela espera",
						valor: `${dinheiroInteiro(ultimo.agente.perdido)} contra ${dinheiroInteiro(ultimo.chegada.perdido)}`,
						nota: "valor médio esperado: quanto o atraso a mais aumenta a chance de cancelar, vezes o valor do pedido",
					},
					{
						id: "agente",
						rotulo: "Resolvidos pelo agente",
						valor: `${numero(corrida.do_agente + encerrados)} de ${numero(total)}`,
						nota:
							`${numero(corrida.do_time)} vão para o time` +
							(encerrados > 0
								? `; inclui ${plural(encerrados, "alarme falso encerrado", "alarmes falsos encerrados")}`
								: ""),
					},
				]}
			/>
			<BarrasComparadas
				medidas={[
					{
						id: "horas",
						titulo: "Horas do time para zerar a fila",
						chegada: chegada.horas_time,
						agente: agente.horas_time,
						formatar: (n) => `${numero(n)} h`,
					},
					{
						id: "cancelamentos",
						titulo: "Cancelamentos esperados (clientes)",
						chegada: corrida.chance_media.chegada * casos,
						agente: corrida.chance_media.agente * casos,
						formatar: numero,
					},
					{
						id: "espera",
						titulo: "Espera média até o tratamento",
						chegada: chegada.espera_media_dias,
						agente: agente.espera_media_dias,
						formatar: emDias,
					},
				]}
			/>
			<section className="cartao cartao-tabela">
				<Tabela
					nome="Comparação entre a ordem de chegada e o agente com o time"
					colunas={[
						{ id: "medida", titulo: "Medida", celula: (l: Linha) => l.medida },
						{
							id: "chegada",
							titulo: "Ordem de chegada",
							numerica: true,
							celula: (l) => l.formatar(l.chegada),
						},
						{
							id: "agente",
							titulo: "Agente e time",
							numerica: true,
							celula: (l) => l.formatar(l.agente),
						},
					]}
					itens={[
						{
							medida: "Chance média de cancelar no dia do tratamento",
							formatar: porcentagem,
							...corrida.chance_media,
						},
						{
							medida: "Ainda em risco no fim do dia 1",
							formatar: dinheiroInteiro,
							chegada: primeiro.chegada.em_risco,
							agente: primeiro.agente.em_risco,
						},
						{
							medida: "Recuperado até zerar a fila",
							formatar: dinheiroInteiro,
							chegada: ultimo.chegada.recuperado,
							agente: ultimo.agente.recuperado,
						},
					]}
					chave={(l) => l.medida}
				/>
			</section>
			<section className="cartao cartao-tabela">
				<Tabela
					nome="Quem é atendido primeiro e quanto custa"
					colunas={[
						{
							id: "medida",
							titulo: "Atendimento e custo",
							celula: (l: Linha) => l.medida,
						},
						{
							id: "chegada",
							titulo: "Ordem de chegada",
							numerica: true,
							celula: (l) => l.formatar(l.chegada),
						},
						{
							id: "agente",
							titulo: "Agente e time",
							numerica: true,
							celula: (l) => l.formatar(l.agente),
						},
					]}
					itens={[
						{
							medida: "Atrasos de mais de 10 dias tratados no dia 1",
							formatar: (n) =>
								`${numero(n)} de ${numero(corrida.atrasos_longos)}`,
							chegada: chegada.atrasos_longos_dia1,
							agente: agente.atrasos_longos_dia1,
						},
						{
							medida: "Clientes de alto valor atendidos no dia 1",
							formatar: (n) =>
								`${numero(n)} de ${numero(corrida.clientes_alto_valor)}`,
							chegada: chegada.alto_valor_dia1,
							agente: agente.alto_valor_dia1,
						},
						{
							medida: "Custo das ações",
							formatar: dinheiroInteiro,
							chegada: corrida.custo_acoes,
							agente: corrida.custo_acoes,
						},
						{
							medida: "Custo da IA (estimativa)",
							formatar: dolares,
							chegada: chegada.custo_ia_usd ?? NaN,
							agente: agente.custo_ia_usd ?? NaN,
						},
					]}
					chave={(l) => l.medida}
				/>
			</section>
			<Pilulas
				nome="O que o gráfico mostra"
				opcoes={[
					{
						id: null,
						rotulo: "Valor recuperado",
						total: dinheiroInteiro(ultimo.agente.recuperado),
					},
					{ id: "fila", rotulo: "Casos na fila", total: casos },
				]}
				ativa={restantes ? "fila" : null}
				escolher={(id) => mudarUrl({ medida: id })}
			/>
			<section className="cartao">
				<CurvaAcumulada
					nome={
						restantes
							? "Casos que ainda estão na fila"
							: "Valor recuperável acumulado"
					}
					curto={restantes ? numero : dinheiroCurto}
					formatar={restantes ? numero : dinheiroInteiro}
					pontos={dias.map((d) => ({
						dia: d.dia,
						agente: d.agente[campo],
						chegada: d.chegada[campo],
					}))}
				/>
			</section>
			<p className="nota">
				Decididos pela IA: <strong>{numero(analisados)}</strong> de{" "}
				{numero(total)}, pela política ou por análise individual.{" "}
				{analisados < total &&
					"O que ela ainda não decidiu conta como trabalho do time: a regra não decide no lugar dela. "}
				{encerrados > 0 &&
					`Do total, ${numero(casos)} estão na fila e ${plural(encerrados, "foi encerrado", "foram encerrados")} como alarme falso. `}
				O time trata {numero(corrida.capacidade_dia)} por dia nos dois lados. Os
				envios são simulados. Num atraso sem entrega, quanto mais o caso espera,
				maior a chance de cancelar pela tabela do desafio, e isso sai do valor
				recuperado. Os outros tipos de exceção não perdem valor com a espera.
			</p>
		</div>
	);
}

/** Quanto a permissão de gasto muda o resultado, com as mesmas decisões da IA. */
function LimitesDeGasto() {
	const consulta = useApi<Limites>("/api/limites");
	return (
		<section className="pilha" aria-labelledby="titulo-limites">
			<h3 id="titulo-limites">E se a IA pudesse gastar mais ou menos?</h3>
			<Consultado
				consulta={consulta}
				altura="14rem"
				vazio={(d) => d.limites.length === 0}
			>
				{({ limites }) => (
					<div className="cartao cartao-tabela">
						<Tabela
							nome="O resultado com cada limite de gasto por dia"
							colunas={[
								{
									id: "limite",
									titulo: "Limite por dia",
									celula: (l: Limites["limites"][number]) =>
										`${dinheiroInteiro(l.teto_por_dia)}${l.atual ? " (em uso)" : ""}`,
								},
								{
									id: "resolvidos",
									titulo: "A IA resolve",
									numerica: true,
									celula: (l) => numero(l.resolvidos),
								},
								{
									id: "time",
									titulo: "Vão para o time",
									numerica: true,
									celula: (l) => numero(l.do_time),
								},
								{
									id: "dias",
									titulo: "Dias para zerar",
									numerica: true,
									celula: (l) => numero(l.dias),
								},
								{
									id: "horas",
									titulo: "Horas do time",
									numerica: true,
									celula: (l) => `${numero(l.horas_time)} h`,
								},
								{
									id: "dia1",
									titulo: "Recuperado no dia 1",
									numerica: true,
									celula: (l) => dinheiroInteiro(l.recuperado_dia1),
								},
							]}
							itens={limites}
							chave={(l) => String(l.teto_por_dia)}
						/>
					</div>
				)}
			</Consultado>
			<p className="nota">
				O limite é a soma de reenvios, refações e reembolsos que saem sem
				aprovação. As decisões da IA são as mesmas em todas as linhas: muda só o
				que ela pode fazer sozinha. O que não cabe espera a aprovação do time.
				Com um limite maior, um erro da IA também custa mais.
			</p>
		</section>
	);
}

type Linha = {
	medida: string;
	formatar: (n: number) => string;
	chegada: number;
	agente: number;
};

/** O singular vale para o número já arredondado: 1,04 aparece como "1 dia". */
const emDias = (n: number) => {
	const texto = numeroDecimal(n);
	return `${texto} ${texto === "1" ? "dia" : "dias"}`;
};

/** NaN: ainda não há análise para medir o custo. */
const dolares = (n: number) =>
	Number.isNaN(n)
		? "sem análises"
		: n.toLocaleString("pt-BR", { style: "currency", currency: "USD" });

function ListaDePremissas() {
	const consulta = useApi<Premissas>("/api/premissas");
	return (
		<details className="cartao dobra" id="premissas">
			<summary>Premissas da conta</summary>
			<Consultado
				consulta={consulta}
				altura="12rem"
				vazio={(d) => d.premissas.length === 0}
			>
				{({ premissas }) => (
					<dl className="linhas premissas">
						{premissas.map((p) => (
							<div key={p.codigo}>
								<dt>{p.rotulo}</dt>
								<dd>{p.valor}</dd>
								{p.justificativa && (
									<dd className="premissa-porque">{p.justificativa}</dd>
								)}
							</div>
						))}
					</dl>
				)}
			</Consultado>
		</details>
	);
}
