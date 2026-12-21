"""O arquivo `politica.json`: a última política que a IA escreveu. Diretrizes por grupo, sem pedido nem cliente."""

from repositories.arquivo_por_pedido import ArquivoPorPedido

ARQUIVO = "politica.json"


class ArquivoDaPolitica(ArquivoPorPedido):
    def __init__(self, versao: int, gravar_no_blob: bool = False) -> None:
        super().__init__(ARQUIVO, "politica", versao, gravar_no_blob)
        self._versao_gravada = versao

    def ultima(self) -> dict | None:
        return self.ler().get("ultima")

    def registrar(self, politica: dict) -> None:
        self.guardar("ultima", {"versao": self._versao_gravada, **politica})
        self.enviar()
