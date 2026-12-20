"""O arquivo `analises.json`, com a análise da IA por pedido: local ou, na rodada com `--blob`, no Blob."""

from repositories.arquivo_por_pedido import ArquivoPorPedido


def nome_do_arquivo(rotulo: str = "") -> str:
    """Um rótulo separa as análises, para comparar modelos sobre a mesma amostra."""
    return f"analises-{rotulo}.json" if rotulo else "analises.json"


class ArquivoDeAnalises(ArquivoPorPedido):
    def __init__(self, versao: int, rotulo: str = "", gravar_no_blob: bool = False) -> None:
        super().__init__(nome_do_arquivo(rotulo), "analises", versao, gravar_no_blob)
