"""Os pedidos dos arquivos do desafio, limpos e com o prazo correto. Nenhum cálculo de risco mora aqui."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

from repositories import armazenamento
from services.prazos import data_prometida, dias_uteis_de_atraso

# Do menos para o mais avançado. Nas linhas repetidas só o status muda, e a ordem no
# arquivo não indica qual é a mais nova. Vale o status mais avançado.
STATUS_POR_AVANCO = ["aberta", "em_analise", "aguardando_cliente", "aguardando_transportadora"]


class DadosIndisponiveis(Exception):
    """Os arquivos de dados não existem ou estão incompletos."""


@dataclass(frozen=True)
class Cliente:
    n_pedidos: int
    receita_acumulada: float
    contatos_12_meses: int = 0


@dataclass(frozen=True)
class Rota:
    """Condição contratada com uma transportadora para um estado."""

    sla_dias_uteis: int
    frete: float


Rotas = dict[tuple[str, str], Rota]  # (transportadora, uf)


@dataclass(frozen=True)
class Pedido:
    order_id: str
    customer_id: str
    marca: str
    produto: str
    sku: str
    valor: float
    qtd_itens: int
    brinde: bool
    tipo: str
    status: str
    transportadora: str
    uf: str
    cidade: str
    cd: str
    turno: str
    maquina: str | None
    lote: str
    frete: float
    cliente: Cliente
    data_pedido: date
    data_abertura: date
    data_entrega: date | None
    prometida_sistema: date
    prometida_correta: date
    dias_atraso: int
    linhas_no_arquivo: int = 1  # mais de uma quando o pedido vem repetido

    @property
    def entregue(self) -> bool:
        return self.data_entrega is not None

    @property
    def alarme_falso(self) -> bool:
        return self.tipo == "atraso_entrega" and self.dias_atraso == 0


def remover_repetidas(linhas: Iterable[dict[str, str]]) -> list[dict[str, str]]:
    """Uma linha por pedido, com o status mais avançado entre as repetidas."""
    unicas: dict[str, dict[str, str]] = {}
    for linha in linhas:
        atual = unicas.get(linha["order_id"])
        if atual is None or _avanco(linha) > _avanco(atual):
            unicas[linha["order_id"]] = linha
    return list(unicas.values())


def _avanco(linha: dict[str, str]) -> int:
    return STATUS_POR_AVANCO.index(linha["status"])


def carregar(pasta: Path | None = None) -> tuple[list[Pedido], Rotas]:
    """Sem pasta, lê do Vercel Blob se ele estiver conectado; senão, da pasta padrão."""
    try:
        clientes = {
            linha["customer_id"]: Cliente(
                int(linha["n_pedidos"]),
                float(linha["receita_acumulada"]),
                int(linha["n_contatos_atendimento"]),
            )
            for linha in armazenamento.ler_csv("clientes.csv", pasta)
        }
        rotas = {
            (linha["transportadora"], linha["uf_atendida"]): Rota(
                int(linha["sla_contratado_dias_uteis"]),
                float(linha["custo_medio_frete"]),
            )
            for linha in armazenamento.ler_csv("transportadoras.csv", pasta)
        }
        brutas = armazenamento.ler_csv("pedidos_excecao.csv", pasta)
        repeticoes = Counter(linha["order_id"] for linha in brutas)
        pedidos = [
            replace(_montar_pedido(linha, clientes, rotas), linhas_no_arquivo=repeticoes[linha["order_id"]])
            for linha in remover_repetidas(brutas)
        ]
        return pedidos, rotas
    except armazenamento.ArquivoIndisponivel as erro:
        raise DadosIndisponiveis(str(erro)) from erro
    except (KeyError, ValueError) as erro:
        raise DadosIndisponiveis("Os arquivos de dados estão incompletos ou fora do formato.") from erro


def _montar_pedido(linha: dict[str, str], clientes: dict[str, Cliente], rotas: Rotas) -> Pedido:
    rota = rotas[linha["transportadora"], linha["uf"]]
    data_pedido = date.fromisoformat(linha["data_pedido"])
    entrega = date.fromisoformat(linha["data_entrega"]) if linha["data_entrega"] else None
    prometida = data_prometida(data_pedido, rota.sla_dias_uteis)
    return Pedido(
        order_id=linha["order_id"],
        customer_id=linha["customer_id"],
        marca=linha["marca"],
        produto=linha["descricao_produto"],
        sku=linha["sku"],
        valor=float(linha["valor"]),
        qtd_itens=int(linha["qtd_itens"]),
        brinde=linha["brinde_no_pedido"] == "True",
        tipo=linha["tipo_excecao"],
        status=linha["status"],
        transportadora=linha["transportadora"],
        uf=linha["uf"],
        cidade=linha["cidade"],
        cd=linha["cd"],
        turno=linha["turno"],
        maquina=linha["maquina"] or None,
        lote=linha["lote_produto"],
        frete=rota.frete,
        cliente=clientes[linha["customer_id"]],
        data_pedido=data_pedido,
        data_abertura=date.fromisoformat(linha["data_abertura_excecao"]),
        data_entrega=entrega,
        prometida_sistema=date.fromisoformat(linha["data_prometida"]),
        prometida_correta=prometida,
        dias_atraso=dias_uteis_de_atraso(prometida, entrega),
    )
