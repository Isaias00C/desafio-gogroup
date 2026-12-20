"""O arquivo `execucoes.json`: a caixa de saída do agente, com o que ele mandou ou passou para uma pessoa."""

from repositories.arquivo_por_pedido import ArquivoPorPedido

ARQUIVO = "execucoes.json"


class ArquivoDeExecucoes(ArquivoPorPedido):
    def __init__(self, versao: int) -> None:
        super().__init__(ARQUIVO, "execucoes", versao)
