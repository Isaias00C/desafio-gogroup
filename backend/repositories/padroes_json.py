"""O arquivo `padroes.json`: o que a última investigação do agente encontrou. Só totais, sem pedido."""

from repositories.arquivo_por_pedido import ArquivoPorPedido

ARQUIVO = "padroes.json"


class ArquivoDePadroes(ArquivoPorPedido):
    def __init__(self, versao: int, gravar_no_blob: bool = False) -> None:
        super().__init__(ARQUIVO, "investigacao", versao, gravar_no_blob)
        self._versao_gravada = versao

    def ultima(self) -> dict | None:
        return self.ler().get("ultima")

    def registrar(self, investigacao: dict) -> None:
        self.guardar("ultima", {"versao": self._versao_gravada, **investigacao})
        self.enviar()
