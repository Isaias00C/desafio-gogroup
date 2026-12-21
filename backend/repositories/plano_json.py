"""O arquivo `plano.json`: o último plano do dia que o agente montou. Só totais por tipo de problema, sem pedido."""

from repositories.arquivo_por_pedido import ArquivoPorPedido

ARQUIVO = "plano.json"


class ArquivoDoPlano(ArquivoPorPedido):
    def __init__(self, versao: int, gravar_no_blob: bool = False) -> None:
        super().__init__(ARQUIVO, "plano", versao, gravar_no_blob)
        self._versao_gravada = versao

    def ultimo(self) -> dict | None:
        return self.ler().get("ultimo")

    def registrar(self, plano: dict) -> None:
        self.guardar("ultimo", {"versao": self._versao_gravada, **plano})
        self.enviar()
