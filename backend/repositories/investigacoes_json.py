"""O arquivo `investigacoes.json`, com o que o agente investigou."""

from repositories.arquivo_por_pedido import ArquivoPorPedido

ARQUIVO = "investigacoes.json"


class ArquivoDeInvestigacoes(ArquivoPorPedido):
    def __init__(self, versao: int) -> None:
        super().__init__(ARQUIVO, "investigacoes", versao)
