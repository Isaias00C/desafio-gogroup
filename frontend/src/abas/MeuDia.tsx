import { falhaUnica, useApi, type Consulta } from "../api.ts";
import CasosSimulados from "../componentes/CasosSimulados.tsx";
import Consultado from "../componentes/Consultado.tsx";
import Link from "../componentes/Link.tsx";
import Pendencias, { POR_PAGINA } from "../componentes/Pendencias.tsx";
import PlanoDoDia from "../componentes/PlanoDoDia.tsx";
import ResumoDia from "../componentes/ResumoDia.tsx";
import { plural } from "../formato.ts";
import { useLiberadosHoje } from "../liberadosHoje.ts";
import type {
	Acompanhamento,
	Briefing,
	Pendencias as DadosPendencias,
} from "../tipos.ts";
import { paginaDe, useParametros } from "../url.ts";

/** Endereço desta aba com ou sem a lista da simulação, mantendo o filtro e a página de cada uma. */
function endereco(parametros: URLSearchParams, lista: "simulacao" | null) {
	const novos = new URLSearchParams(parametros);
	novos.set("aba", "dia");
	if (lista) novos.set("lista", lista);
	else novos.delete("lista");
	return `?${novos}`;
}

export default function MeuDia() {
	const parametros = useParametros();
	const simulacao = parametros.get("lista") === "simulacao";
	const pagina = paginaDe(parametros, "pag_sim");
	const briefing = useApi<Briefing>("/api/briefing");
	const liberadosHoje = useLiberadosHoje();
	// Os casos do dia vêm todos de uma vez (até 150): a tela mostra poucos por página.
	const pendencias = useApi<DadosPendencias>("/api/pendencias?por_pagina=150");
	// Os simulados passam de 150: vêm da API uma página por vez.
	const acompanhamento = useApi<Acompanhamento>(
		`/api/acompanhamento?por_pagina=${POR_PAGINA}&pagina=${pagina}`,
	);

	if (simulacao) {
		return (
			<div className="tela">
				<CasosSimulados
					consulta={acompanhamento}
					pagina={pagina}
					porPagina={POR_PAGINA}
					voltar={endereco(parametros, null)}
				/>
			</div>
		);
	}

	const falha = falhaUnica([pendencias, briefing, liberadosHoje, acompanhamento]);
	const link = (
		<LinkSimulacao
			consulta={acompanhamento}
			href={endereco(parametros, "simulacao")}
		/>
	);

	return (
		<div className="tela">
			<h2 className="titulo-dia">Exceções em aberto</h2>
			<ResumoDia
				briefing={briefing}
				liberados={liberadosHoje}
			/>
			{falha && <Consultado consulta={falha}>{() => null}</Consultado>}
			<PlanoDoDia />
			{!pendencias.erro && (
				<Consultado consulta={pendencias} altura="30rem">
					{(dados) => <Pendencias dados={dados} link={link} />}
				</Consultado>
			)}
			{/* Sem a lista de hoje, o caminho para a simulação continua na tela. */}
			{!pendencias.dados && !acompanhamento.erro && <div className="rodape-dia">{link}</div>}
		</div>
	);
}

function LinkSimulacao({
	consulta,
	href,
}: {
	consulta: Consulta<Acompanhamento>;
	href: string;
}) {
	// O erro já está no aviso único da tela.
	if (consulta.erro) return null;
	return (
		<Consultado consulta={consulta} altura="2.75rem">
			{(dados) => {
				const { total } = dados.precisam_de_pessoa_total;
				if (total === 0)
					return <p>Na simulação, nenhum caso vai precisar de você.</p>;
				return (
					<Link href={href} className="link-simulacao">
						Na simulação: {plural(total, "caso vai", "casos vão")} precisar de
						você
					</Link>
				);
			}}
		</Consultado>
	);
}
