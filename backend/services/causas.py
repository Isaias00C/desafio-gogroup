"""As causas das exceções.

`analisar_causas` mostra as maiores, que o agente de IA aponta (ver `agente.padroes`). `DE_PROCESSO` não
alimenta mais as causas da IA: serve ao aviso por pedido (`alerta_do_pedido`) que entra na análise de cada caso.
O erro no cálculo do prazo vem à parte (`medir_prazo_errado`): quem o achou foi o código, não a IA.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from services import padroes
from services.fila import Excecao
from services.pedidos import Pedido
from services.risco import provavel_extravio
from utils import rotulos

NORDESTE = frozenset({"AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"})


@dataclass(frozen=True)
class Causa:
    codigo: str
    titulo: str
    excecao: str
    universo: Callable[[Pedido], bool]  # todos os casos daquele tipo de exceção
    padrao: Callable[[Pedido], bool]  # dentro do universo, os que seguem o padrão
    acao: str
    responsavel: str
    alerta: str | None = None  # o que observar ao tratar um pedido desta causa

    def inclui(self, pedido: Pedido) -> bool:
        return self.universo(pedido) and self.padrao(pedido)


DE_PROCESSO = [
    Causa(
        codigo="rota_express_nordeste",
        titulo="Rota Express no Nordeste",
        excecao="Atraso e rastreio parado, sem os alarmes falsos",
        universo=lambda p: p.tipo in ("atraso_entrega", "rastreio_parado") and not p.alarme_falso,
        padrao=lambda p: p.transportadora == "Rota Express" and p.uf in NORDESTE,
        acao="Cobrar o prazo contratado e passar parte dos pedidos da região para outra transportadora",
        responsavel="Logística",
        alerta="Se for reenviar, use outra transportadora: a Rota Express concentra os atrasos no Nordeste.",
    ),
    Causa(
        codigo="data_prometida_errada",
        titulo="Data prometida em dias corridos",
        excecao="Atraso na entrega",
        universo=lambda p: p.tipo == "atraso_entrega",
        padrao=lambda p: p.alarme_falso,
        acao="Corrigir o sistema para calcular a data prometida em dias úteis, com feriados",
        responsavel="Tecnologia",
    ),
    Causa(
        codigo="cd2_noite",
        titulo="CD2, turno da noite",
        excecao="Item faltante",
        universo=lambda p: p.tipo == "item_faltante",
        padrao=lambda p: p.cd == "CD2" and p.turno == "noite",
        acao="Conferir os itens e o brinde antes de fechar a caixa no turno da noite",
        responsavel="Operação do CD2",
        alerta="Confira todos os itens, e o brinde se houver, antes de fechar a nova caixa.",
    ),
    Causa(
        codigo="carga_norte",
        titulo="Carga Norte",
        excecao="Avaria no transporte",
        universo=lambda p: p.tipo == "avaria_transporte",
        padrao=lambda p: p.transportadora == "Carga Norte",
        acao="Rever o manuseio com a transportadora e reforçar a embalagem dos envios por ela",
        responsavel="Logística",
        alerta="Se for reenviar, use outra transportadora ou reforce a embalagem: a Carga Norte concentra as avarias.",
    ),
    Causa(
        codigo="impressora_imp_02",
        titulo="Impressora IMP-02",
        excecao="Falha de personalização",
        universo=lambda p: p.tipo == "falha_personalizacao",
        padrao=lambda p: p.maquina == "IMP-02",
        acao="Fazer a manutenção da impressora e conferir as peças antes da separação",
        responsavel="Produção do CD1",
        alerta="Refaça em outra impressora: a IMP-02 concentra as falhas.",
    ),
    Causa(
        codigo="lote_l2607_b",
        titulo="Produto APC-1067, lote L2607-B",
        excecao="Vazamento de produto",
        universo=lambda p: p.tipo == "vazamento_produto",
        padrao=lambda p: p.sku == "APC-1067" and p.lote == "L2607-B",
        acao="Bloquear o estoque do lote e investigar a vedação da embalagem",
        responsavel="Qualidade",
        alerta="Não reenvie uma unidade do lote L2607-B: é o lote que está vazando.",
    ),
    Causa(
        codigo="estoque_kokeshi",
        titulo="Estoque da marca Kokeshi",
        excecao="Ruptura pós-venda",
        universo=lambda p: p.tipo == "ruptura_pos_venda",
        padrao=lambda p: p.marca == "Kokeshi",
        acao="Conferir o estoque do site com o físico e manter uma reserva de segurança",
        responsavel="Planejamento de estoque",
        alerta="Confirme o estoque físico antes de oferecer troca: as rupturas se concentram nesta marca.",
    ),
]


def causa_do_pedido(pedido: Pedido) -> Causa | None:
    """Só causas de processo: as demais não explicam o que aconteceu."""
    return next((causa for causa in DE_PROCESSO if causa.inclui(pedido)), None)


def alerta_do_pedido(pedido: Pedido) -> str | None:
    """O que observar antes de agir, para não repetir o mesmo erro."""
    causa = causa_do_pedido(pedido)
    avisos = [causa.alerta] if causa and causa.alerta else []
    if pedido.tipo == "devolvido_transportadora":
        avisos.append("Confirme o endereço com o cliente antes de reenviar, para o pedido não voltar de novo.")
    if provavel_extravio(pedido):
        avisos.append("Confirme com a transportadora que o pedido não está em rota antes de enviar outro.")
    return " ".join(avisos) or None


def medir_prazo_errado(pedidos: Sequence[Pedido]) -> dict:
    """O sistema promete a data em dias corridos, e a regra do negócio usa dias úteis: parte dos atrasos não existe."""
    atrasos = [p for p in pedidos if p.tipo == "atraso_entrega"]
    falsos = [p for p in atrasos if p.alarme_falso]
    entregues = sum(p.entregue for p in falsos)
    causa = next(c for c in DE_PROCESSO if c.codigo == "data_prometida_errada")
    return {
        "pedidos": len(pedidos),
        "data_antes_da_correta": sum(p.prometida_sistema < p.prometida_correta for p in pedidos),
        "atrasos_abertos": len(atrasos),
        "alarmes_falsos": len(falsos),
        "entregues_no_prazo": entregues,
        "ainda_no_prazo": len(falsos) - entregues,
        "acao": causa.acao,
        "responsavel": causa.responsavel,
    }


def analisar_causas(fila: Sequence[Excecao], guardada: Mapping | None) -> dict:
    """As maiores causas que o agente apontou, medidas na fila de agora.

    O agente escolhe o recorte e escreve os textos; o código conta e soma o valor em risco. A ordem é a que o agente registrou.
    Só entra o que ainda se concentra, e cada pedido conta em uma causa só. Sem investigação, não há causa.
    """
    total = _somar(list(fila))
    causas, usados = [], set()
    pedidos = [e.pedido for e in fila]
    risco = {e.pedido.order_id: e.risco.total for e in fila}
    for padrao in (guardada or {}).get("padroes", []):
        medida = padroes.medir(pedidos, padrao["tipo"], padrao["filtros"])
        ids = {p.order_id for p in padroes.membros(pedidos, padrao["tipo"], padrao["filtros"])}
        if not padroes.concentra(medida) or ids & usados:
            continue
        usados |= ids
        causas.append({
            "codigo": _codigo(padrao),
            "titulo": ", ".join(f"{padroes.DIMENSOES[d]}: {v}" for d, v in padrao["filtros"].items()),
            "excecao": rotulos.TIPOS[padrao["tipo"]],
            **medida,
            "valor_em_risco": round(sum(risco[i] for i in ids), 2),
            **{campo: padrao[campo] for campo in padroes.TAMANHOS},
        })
    causas = causas[: padroes.MAXIMO_DE_PADROES]  # a ordem é a do agente: o código não reordena
    nas_causas = {"quantidade": sum(c["casos"] for c in causas), "valor_em_risco": _soma(c["valor_em_risco"] for c in causas)}
    return {
        "causas": causas,
        "resumo": {
            "causas": nas_causas,
            "resto": {
                "quantidade": total["quantidade"] - nas_causas["quantidade"],
                "valor_em_risco": round(total["valor_em_risco"] - nas_causas["valor_em_risco"], 2),
            },
        },
        "prazo_errado": medir_prazo_errado(pedidos),
        "investigacao": {"feito_em": guardada["feito_em"], "consultas": guardada["consultas"]} if guardada else None,
    }


def _codigo(padrao: Mapping) -> str:
    return "|".join([padrao["tipo"], *(f"{d}={v}" for d, v in sorted(padrao["filtros"].items()))])


def _soma(valores) -> float:
    return round(sum(valores), 2)


def _somar(fila: list[Excecao]) -> dict:
    return {"quantidade": len(fila), "valor_em_risco": _soma(e.risco.total for e in fila)}
