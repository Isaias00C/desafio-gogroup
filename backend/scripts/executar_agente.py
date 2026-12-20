"""Desligado. Quem executa é a análise da IA depois das travas: use `python -m scripts.rodada`."""

from agente.laco import Conversar, RespostaInvalida
from agente.provedores import FalhaDoModelo, LimiteAtingido, SemChave
from agente.ritmo import CotaDoScript
from repositories import correio
from services.decisao import ROTULOS
from services.execucoes import Execucoes
from services.fila import Excecao


def executar_lote(fila: tuple[Excecao, ...], feitas: Execucoes, conversar: Conversar, maximo: int) -> dict[str, int]:
    """Devolve quantos casos a IA enviou e quantos passou para uma pessoa."""
    contagem = {"enviado": 0, "passou_para_pessoa": 0}
    for posicao, excecao in enumerate(feitas.pendentes(fila)[:maximo], start=1):
        try:
            guardada = feitas.executar(excecao, conversar)
        except RespostaInvalida:
            print(f"{posicao}: sem resposta válida", flush=True)
            continue
        except (CotaDoScript, LimiteAtingido, FalhaDoModelo, SemChave, correio.FalhaNoEnvio) as erro:
            print(f"Parou antes do fim: {type(erro).__name__}")
            break
        contagem[guardada["resultado"]] += 1
        acao = ROTULOS[guardada["acao"]].lower()
        como = f"e-mail ({guardada['envio']})" if guardada["envio"] else "passou para uma pessoa"
        print(f"{posicao}: {acao}, {como}", flush=True)
    return contagem


def main() -> None:
    raise SystemExit("Desligado: quem executa é a análise da IA depois das travas. Use python -m scripts.rodada.")


if __name__ == "__main__":
    main()
