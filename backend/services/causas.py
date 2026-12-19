"""Onde as exceções se concentram. Cada pedido cai em exatamente uma causa."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from services.fila import Excecao
from services.pedidos import Pedido
from services.risco import provavel_extravio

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


def _sem_padrao(codigo: str, tipo: str, excecao: str, acao: str) -> Causa:
    return Causa(
        codigo=codigo,
        titulo=f"{excecao}, sem causa dominante",
        excecao=excecao,
        universo=lambda p: p.tipo == tipo,
        padrao=lambda p: True,
        acao=acao,
        responsavel="Atendimento",
    )


CASO_A_CASO = [
    _sem_padrao(
        "devolucao", "devolvido_transportadora", "Devolvido pela transportadora",
        "Confirmar o endereço e reenviar",
    ),
    _sem_padrao("pagamento", "pagamento_pendente", "Pagamento pendente", "Lembrar o cliente do pagamento"),
    _sem_padrao("endereco", "endereco_divergente", "Endereço divergente", "Confirmar o endereço com o cliente"),
    _sem_padrao("extravio", "extravio", "Extravio", "Reenviar e cobrar a transportadora"),
    Causa(
        codigo="fora_dos_padroes",
        titulo="Demais casos, fora das causas de processo",
        excecao="Tipos que têm uma causa de processo",
        universo=lambda p: any(causa.universo(p) for causa in DE_PROCESSO),
        padrao=lambda p: not any(causa.inclui(p) for causa in DE_PROCESSO),
        acao="Tratar cada pedido conforme a posição na fila",
        responsavel="Atendimento",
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


def analisar_causas(fila: Sequence[Excecao]) -> dict:
    processo = _medir_grupo(DE_PROCESSO, "processo", fila)
    caso_a_caso = _medir_grupo(CASO_A_CASO, "caso_a_caso", fila)
    return {
        "causas": processo + caso_a_caso,
        "resumo": {"processo": _somar(processo), "caso_a_caso": _somar(caso_a_caso)},
    }


def _medir_grupo(causas: list[Causa], tratamento: str, fila: Sequence[Excecao]) -> list[dict]:
    medidas = [_medir(causa, tratamento, fila) for causa in causas]
    return sorted(medidas, key=lambda medida: -medida["valor_em_risco"])


def _medir(causa: Causa, tratamento: str, fila: Sequence[Excecao]) -> dict:
    casos = [e for e in fila if causa.inclui(e.pedido)]
    total = sum(causa.universo(e.pedido) for e in fila)
    return {
        "codigo": causa.codigo,
        "titulo": causa.titulo,
        "excecao": causa.excecao,
        "casos": len(casos),
        "total": total,
        "percentual": round(100 * len(casos) / total, 1) if total else 0.0,
        "valor_em_risco": round(sum(e.risco.total for e in casos), 2),
        "tratamento": tratamento,
        "acao": causa.acao,
        "responsavel": causa.responsavel,
    }


def _somar(medidas: list[dict]) -> dict[str, float]:
    return {
        "quantidade": sum(m["casos"] for m in medidas),
        "valor_em_risco": round(sum(m["valor_em_risco"] for m in medidas), 2),
    }
