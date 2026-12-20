"""Gera a leitura da IA para cada resposta do catálogo. Uso: uv run python -m scripts.gerar_leituras

Só pede o que ainda não foi gerado com o texto atual e grava a cada resposta. Manda ao
modelo o texto do catálogo e a situação genérica, nunca dado de pedido.
"""

from datetime import UTC, datetime

from agente import leituras as agente_leituras
from agente.leituras import pedir_leitura
from agente.provedores import FalhaDoModelo, LimiteAtingido, SemChave
from agente.ritmo import CotaDoScript, Ritmo
from agente.roteador import Medidor
from repositories import leituras_json
from services import leituras
from utils.ambiente import carregar_env


def relatar_acertos(prontas: dict[str, dict]) -> None:
    """Três medidas: o que o modelo leu, o passo que ele escolheu e o que o caso faz com a política."""
    combinacoes = leituras.combinacoes()
    medidas = {"leitura": [], "passo do modelo": [], "passo com a política": []}
    for tipo, codigo in combinacoes:
        chave = f"{tipo}/{codigo}"
        leitura = prontas.get(chave)
        esperada = leituras.CATALOGO[tipo][codigo]
        if leitura is None:
            for erros in medidas.values():
                erros.append(f"  {chave}: sem leitura")
            continue
        if esperada.lido and not leituras.leu_certo(tipo, codigo, leitura):
            medidas["leitura"].append(f"  {chave}: leu {leitura['leitura']}, esperado {esperada.lido}")
        passos = {
            "passo do modelo": (leitura["passo"], leitura.get("acao_proposta")),
            "passo com a política": leituras.passo_com_politica(tipo, codigo, leitura),
        }
        for nome, (passo, acao) in passos.items():
            if not leituras.acertou(tipo, codigo, passo, acao):
                medidas[nome].append(
                    f"  {chave}: deu {passo} {acao or ''}, esperado {esperada.esperado} {esperada.acao_esperada or ''}"
                )
    com_leitura = sum(leituras.CATALOGO[t][c].lido is not None for t, c in combinacoes)
    for nome, erros in medidas.items():
        total = com_leitura if nome == "leitura" else len(combinacoes)
        print(f"Acertos ({nome}): {total - len(erros)} de {total}")
        for erro in erros:
            print(erro)
    print("A política vem do mesmo documento que o passo esperado: a última medida não mede a IA.")


def main() -> None:
    carregar_env()
    guardadas = leituras_json.ler_arquivo()
    prontas = leituras.vigentes(guardadas)
    ritmo = Ritmo(maximo_de_chamadas=45)
    faltam = [(t, c) for t, c in leituras.combinacoes() if f"{t}/{c}" not in prontas]
    print(f"{len(prontas)} leituras prontas, {len(faltam)} a gerar", flush=True)
    try:
        for tipo, codigo in faltam:
            medidor = Medidor(ritmo)
            leitura = pedir_leitura(medidor, tipo, codigo)
            if leitura is None:
                print(f"{tipo}/{codigo}: sem leitura válida", flush=True)
                continue
            guardadas[f"{tipo}/{codigo}"] = {
                **leitura,
                "entrada": agente_leituras.assinatura(tipo, codigo),
                **medidor.registro(),
                "gerado_em": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            leituras_json.gravar(guardadas)
            print(f"{tipo}/{codigo}: {leitura['passo']} ({leitura['confianca']})", flush=True)
    except (CotaDoScript, LimiteAtingido, FalhaDoModelo, SemChave) as erro:
        print(f"Parou antes do fim: {type(erro).__name__}")
    print(ritmo.relatorio())
    relatar_acertos(leituras.vigentes(guardadas))


if __name__ == "__main__":
    main()
