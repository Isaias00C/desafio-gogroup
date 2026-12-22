"""A ordem pelo esforço e a investigação de padrões, com pedidos inventados e sem chamar modelo."""

import json
from dataclasses import replace
from datetime import date

import pytest

from agente import padroes as agente_padroes
from scripts.investigar_padroes import investigar
from services import esforco, padroes
from services.causas import analisar_causas
from services.fila import montar_fila, organizar
from utils import rotulos


def test_o_nivel_da_ia_vale_e_sem_ele_o_codigo_estima():
    assert esforco.classificar("simples", "baixa", []) == ("simples", "ia")
    assert esforco.classificar(None, "alta", ["risco_alto"]) == ("simples", "estimativa")
    assert esforco.classificar(None, "media", []) == ("media", "estimativa")
    assert esforco.classificar(None, "alta", ["mencao_juridica"]) == ("complexa", "estimativa")


def test_os_simples_vem_antes_mesmo_valendo_menos(criar_pedido, sem_liberacao):
    fila = montar_fila([
        criar_pedido(order_id="CARO", customer_id="A", tipo="extravio", valor=900.0),
        criar_pedido(order_id="BARATO", customer_id="B", tipo="extravio", valor=100.0),
    ])
    assert [e.pedido.order_id for e in fila] == ["CARO", "BARATO"]

    niveis = {"CARO": esforco.NIVEIS.index("complexa"), "BARATO": esforco.NIVEIS.index("simples")}
    nova = organizar([replace(e, complexidade=niveis[e.pedido.order_id]) for e in fila])

    assert [e.pedido.order_id for e in nova] == ["BARATO", "CARO"]


def _pedidos(criar_pedido):
    """30 falhas de personalização, 24 delas na IMP-02, e 30 extravios espalhados pelas impressoras."""
    falhas = [
        criar_pedido(order_id=f"F{i}", tipo="falha_personalizacao", maquina="IMP-02" if i < 24 else "IMP-01")
        for i in range(30)
    ]
    outros = [
        criar_pedido(order_id=f"X{i}", tipo="extravio", maquina="IMP-02" if i < 3 else "IMP-01")
        for i in range(30)
    ]
    return falhas + outros


def _padrao(valor="IMP-02", explicacao="A impressora parece precisar de manutenção."):
    return {
        "tipo": "falha_personalizacao", "filtros": [{"dimensao": "maquina", "valor": valor}],
        "explicacao": explicacao, "acao": "Fazer a manutenção.", "responsavel": "Produção",
    }


def test_o_codigo_so_aceita_o_que_se_concentra(criar_pedido):
    pedidos = _pedidos(criar_pedido)

    aceitos, recusas = padroes.conferir(
        pedidos, [_padrao(), _padrao("IMP-01"), _padrao(explicacao="São 99% dos casos.")]
    )

    assert [a["filtros"] for a in aceitos] == [{"maquina": "IMP-02"}]
    assert len(recusas) == 2
    assert padroes.medir(pedidos, "falha_personalizacao", {"maquina": "IMP-02"}) == {
        "casos": 24, "total": 30, "percentual": 80.0, "percentual_nos_outros": 10.0,
    }


def _resposta(nome, argumentos):
    chamada = {"id": "1", "function": {"name": nome, "arguments": json.dumps(argumentos)}}
    return {"choices": [{"message": {"tool_calls": [chamada]}}], "usage": {}}


class _Modelo:
    def __init__(self, *respostas):
        self.respostas, self.recebidas = list(respostas), []

    def __call__(self, mensagens, ferramentas, escolha, tempo_limite):
        self.recebidas.append([m.get("content") for m in mensagens])
        return self.respostas.pop(0)


CRUZAR = _resposta("cruzar", {"cruzamentos": [{"tipo": "falha_personalizacao", "dimensoes": ["maquina"]}]})


def test_o_agente_cruza_corrige_e_registra(criar_pedido):
    modelo = _Modelo(
        CRUZAR,
        _resposta("registrar_padroes", {"padroes": [_padrao("IMP-01")]}),
        _resposta("registrar_padroes", {"padroes": [_padrao()]}),
    )

    achado = agente_padroes.investigar(_pedidos(criar_pedido), modelo)

    assert achado["consultas"] == 1 and len(achado["padroes"]) == 1
    assert "IMP-02: 24 de 30 (80.0%" in modelo.recebidas[1][-1]
    assert "F1" not in json.dumps(modelo.recebidas)  # só contagens vão para o modelo


def test_com_os_mesmos_dados_nao_chama_o_modelo_de_novo(criar_pedido):
    pedidos = _pedidos(criar_pedido)
    modelo = _Modelo(CRUZAR, _resposta("registrar_padroes", {"padroes": [_padrao()]}))

    assert investigar(pedidos, modelo, no_blob=False) == 1
    assert investigar(pedidos, _Modelo(), no_blob=False) is None


def _guardada(pedidos, *registrados):
    """Como fica no arquivo: só o que o código aceitou, com os filtros em dicionário."""
    aceitos, _ = padroes.conferir(pedidos, list(registrados))
    return {"feito_em": "2026-12-20T10:00:00Z", "consultas": 3, "padroes": aceitos}


def test_o_agente_ve_o_valor_em_risco_e_nunca_um_pedido(criar_pedido):
    pedidos = _pedidos(criar_pedido)
    riscos = {p.order_id: 10.0 for p in pedidos}
    modelo = _Modelo(CRUZAR, _resposta("registrar_padroes", {"padroes": [_padrao()]}))

    agente_padroes.investigar(pedidos, modelo, riscos)

    assert "falha_personalizacao: 30 casos, R$ 300,00 em risco" in modelo.recebidas[0][-1]
    assert "IMP-02: 24 de 30 (80.0%, nos outros 10.0%), R$ 240,00 em risco" in modelo.recebidas[1][-1]
    assert "F1" not in json.dumps(modelo.recebidas)


def test_a_aba_mostra_a_causa_com_o_valor_em_risco_e_o_que_sobra(criar_pedido):
    pedidos = _pedidos(criar_pedido)
    fila = montar_fila(pedidos)

    resultado = analisar_causas(fila, _guardada(pedidos, _padrao()))

    [causa] = resultado["causas"]
    esperado = sum(e.risco.total for e in fila if e.pedido.tipo == "falha_personalizacao" and e.pedido.maquina == "IMP-02")
    assert (causa["titulo"], causa["excecao"], causa["casos"], causa["total"]) == (
        "Impressora: IMP-02", "Falha de personalização", 24, 30,
    )
    assert causa["valor_em_risco"] == pytest.approx(esperado)
    assert resultado["resumo"]["causas"]["quantidade"] + resultado["resumo"]["resto"]["quantidade"] == 60
    assert resultado["investigacao"] == {"feito_em": "2026-12-20T10:00:00Z", "consultas": 3}


def test_sem_investigacao_nao_ha_causa(criar_pedido):
    fila = montar_fila(_pedidos(criar_pedido))

    resultado = analisar_causas(fila, None)

    assert resultado["causas"] == [] and resultado["investigacao"] is None
    assert resultado["resumo"]["resto"]["quantidade"] == 60


def test_o_prazo_errado_aparece_mesmo_sem_investigacao(criar_pedido):
    certa = date(2026, 9, 8)
    pedidos = [
        criar_pedido(order_id="A1", tipo="atraso_entrega", data_entrega=certa),  # entregue no prazo
        criar_pedido(order_id="A2", tipo="atraso_entrega"),  # ainda no prazo
        criar_pedido(order_id="A3", tipo="atraso_entrega", dias_atraso=4),  # atraso de verdade
        criar_pedido(order_id="A4", prometida_sistema=certa),  # data certa, outro problema
    ]

    prazo = analisar_causas(montar_fila(pedidos), None)["prazo_errado"]

    assert (prazo["pedidos"], prazo["data_antes_da_correta"]) == (4, 3)
    assert (prazo["atrasos_abertos"], prazo["alarmes_falsos"]) == (3, 2)
    assert (prazo["entregues_no_prazo"], prazo["ainda_no_prazo"]) == (1, 1)
    assert prazo["acao"] and prazo["responsavel"] == "Tecnologia"


def test_o_que_deixou_de_se_concentrar_sai_da_aba(criar_pedido):
    pedidos = _pedidos(criar_pedido)
    guardada = _guardada(pedidos, _padrao())
    guardada["padroes"][0]["filtros"] = {"maquina": "IMP-01"}  # os dados mudaram: o recorte não se concentra mais

    assert analisar_causas(montar_fila(pedidos), guardada)["causas"] == []


TIPOS_DAS_CAUSAS = [
    "extravio", "falha_personalizacao", "avaria_transporte", "item_faltante", "vazamento_produto", "ruptura_pos_venda",
]


def _seis_causas(criar_pedido):
    """Seis tipos, cada um com 10 casos numa transportadora própria e 2 em outra; valores diferentes."""
    pedidos = [
        criar_pedido(
            order_id=f"{tipo}{n}", customer_id=f"{tipo}{n}", tipo=tipo, valor=50.0 * (i + 1),
            transportadora=f"T{i}" if n < 10 else "Z",
        )
        for i, tipo in enumerate(TIPOS_DAS_CAUSAS) for n in range(12)
    ]
    registrados = [
        {**_padrao(), "tipo": tipo, "filtros": [{"dimensao": "transportadora", "valor": f"T{i}"}]}
        for i, tipo in enumerate(TIPOS_DAS_CAUSAS)
    ]
    return pedidos, registrados


def test_a_aba_fica_com_as_cinco_primeiras_na_ordem_do_agente(criar_pedido):
    pedidos, registrados = _seis_causas(criar_pedido)
    fila = montar_fila(pedidos)
    guardada = _guardada(pedidos, *registrados[:5])
    guardada["padroes"].append(_guardada(pedidos, registrados[5])["padroes"][0])  # seis gravadas, a aba mostra cinco

    causas = analisar_causas(fila, guardada)["causas"]

    # O valor cresce com o tipo, e o agente registrou do menor para o maior: o código não reordena.
    valores = [c["valor_em_risco"] for c in causas]
    assert [c["excecao"] for c in causas] == [rotulos.TIPOS[t] for t in TIPOS_DAS_CAUSAS[:5]]
    assert valores == sorted(valores)


def test_o_codigo_recusa_a_sexta_causa_e_o_recorte_que_repete_pedidos(criar_pedido):
    pedidos, registrados = _seis_causas(criar_pedido)

    aceitos, recusas = padroes.conferir(pedidos, registrados)
    assert len(aceitos) == 5 and "no máximo 5" in recusas[0]

    outro, recusas = padroes.conferir(pedidos, [registrados[0], {**registrados[0]}])
    assert len(outro) == 1 and "repete pedidos" in recusas[0]
