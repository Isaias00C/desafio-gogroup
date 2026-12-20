"""O arquivo `rodada.json`: quando a IA rodou pela última vez e quantos casos analisou."""

from repositories.arquivo_por_pedido import ArquivoPorPedido

ARQUIVO = "rodada.json"
VERSAO = 1


class ArquivoDaRodada(ArquivoPorPedido):
    def __init__(self, gravar_no_blob: bool = False) -> None:
        super().__init__(ARQUIVO, "rodada", VERSAO, gravar_no_blob)

    def ultima(self) -> dict | None:
        guardada = self.ler().get("ultima")
        if not guardada:
            return None
        return {campo: guardada.get(campo) for campo in ("quando", "analisados_na_rodada")}

    def registrar(self, quando: str, analisados: int) -> None:
        self.guardar("ultima", {"versao": VERSAO, "quando": quando, "analisados_na_rodada": analisados})
        self.enviar()
