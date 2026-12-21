"""O que a IA decide sozinha na análise: passar o caso adiante e o que consultar. Registros inventados e modelo falso."""

import json
from dataclasses import replace

import pytest

from agente import analise
from services import relatorio_analises
from services.analises import Analises, montar_contexto
from services.analises_na_tela import AnalisesNaTela
from services.fila import montar_fila
from services.pedidos import Rota
from services.regras import carregar_regras

ROTAS = {("Transportadora Teste", "SP"): Rota(3, 10.0), ("Outra Transportadora", "SP"): Rota(2, 77.77)}


def chamada(nome, argumentos, identificador="c1"):
    return {"id": identificador, "type": "function", "function": {"name": nome, "arguments": json.dumps(argumentos)}}


def resposta(*chamadas):
    return {"choices": [{"message": {"tool_calls": list(chamadas)}}], "usage": {"total_tokens": 1}}


def consultar(*nomes):
    return resposta(chamada("consultar_dados", {"consultas": list(nomes)}))


def registrar(**campos):
    return resposta(chamada("registrar_decisao", {
        "alarme_falso": False,
        "diagnostico": "O pedido foi extraviado.",
        "acao": "reenviar",
        "justificativa": "Reenviar resolve o problema.",
        "confianca": "alta",
        "passar_para_pessoa": False,
        "motivo_para_pessoa": "",
        "mensagem": {
            "destinatario": "cd", "assunto": "Pedido T1",
            "texto": "Enviar de novo o produto do pedido T1 e confirmar quando sair.\n\nEquipe de Operações",
        },
        **campos,
    }))


class Modelo:
    def __init__(self, *respostas):
        self.respostas, self.conversas, self.escolhas = list(respostas), [], []

    def __call__(self, mensagens, ferramentas, escolha, tempo_limite):
        self.conversas.append(json.loads(json.dumps(mensagens)))
        self.escolhas.append(escolha)
        return self.respostas.pop(0)


@pytest.fixture
def fila(criar_pedido):
    return tuple(montar_fila([criar_pedido(order_id="T1", customer_id="SEGREDO1", valor=80.0)]))


@pytest.fixture
def contexto(fila):
    return montar_contexto(fila, carregar_regras(), rotas=ROTAS)


@pytest.fixture
def longe(monkeypatch):
    """As opções não estão empatadas: consultar é escolha da IA."""
    monkeypatch.setattr(analise, "DIFERENCA_PEQUENA", 0.0)


def test_a_ia_passa_o_caso_com_o_motivo_e_a_recomendacao(fila, contexto, longe):
    analises = Analises()
    motivo = "O cuidado ao agir não cabe numa mensagem: alguém precisa ver o endereço."
    analises.analisar(fila[0], contexto, Modelo(registrar(passar_para_pessoa=True, motivo_para_pessoa=motivo)))

    [(_, final)] = analises.fechar(fila, contexto, registrar_envios=True)

    assert (final["resultado"], final["barrado_por"], final["acao"]) == ("barrado", "ia", "reenviar")
    assert [t["codigo"] for t in final["travas"]] == ["ia_passou"] and not final.get("envio")
    vista = AnalisesNaTela().ler(fila, carregar_regras())["T1"]
    assert (vista["situacao"], vista["motivo_para_pessoa"]) == ("precisa_de_voce", motivo)
    [do_site] = AnalisesNaTela().aplicar(fila, carregar_regras())
    assert do_site.tratar_hoje and do_site.travas_ia == ("ia_passou",) and do_site.decisao.acao == "reenviar"
    assert "A IA passou para uma pessoa: 1 de 1" in "\n".join(relatorio_analises.resumir([(fila[0], final)], 0))


@pytest.mark.parametrize("campos", [
    {"passar_para_pessoa": None},
    {"passar_para_pessoa": True},  # sem o motivo
    {"passar_para_pessoa": True, "motivo_para_pessoa": "O cliente pagou R$ 999,00."},  # valor inventado
])
def test_passar_adiante_pede_um_motivo_que_confira_com_os_fatos(fila, contexto, longe, campos):
    guardada = Analises().analisar(fila[0], contexto, Modelo(registrar(**campos), registrar()))

    assert len(guardada["recusas"]) == 1 and guardada["motivo_para_pessoa"] is None


def test_campo_que_falta_volta_pelo_nome(fila, contexto, longe):
    modelo = Modelo(registrar(confianca=None, passar_para_pessoa=None), registrar())

    guardada = Analises().analisar(fila[0], contexto, modelo)

    correcao = modelo.conversas[1][-1]["content"]
    assert "o campo confianca veio vazio" in correcao and "preencha passar_para_pessoa" in correcao
    assert not guardada["reprovada"]


def test_a_ia_escolhe_o_que_consultar_e_pode_citar_o_que_leu(fila, contexto, longe):
    analises = Analises()
    citando = registrar(justificativa="Há alternativa na rota, com frete médio de R$ 77,77.")
    modelo = Modelo(consultar("consultar_transportadora"), citando)

    guardada = analises.analisar(fila[0], contexto, modelo)
    [(_, final)] = analises.fechar(fila, contexto)

    assert modelo.escolhas == ["required", "required"] and "77,77" in modelo.conversas[1][-1]["content"]
    assert [c["consulta"] for c in guardada["consultas"]] == ["consultar_transportadora"]
    assert not guardada["recusas"]
    assert final["resultado"] == "executado"  # a conferência refeita na leitura também conhece o consultado
    assert "SEGREDO" not in json.dumps(modelo.conversas)


def test_decidir_sem_consultar_tambem_e_escolha_dela(fila, contexto, longe):
    modelo = Modelo(registrar())

    guardada = Analises().analisar(fila[0], contexto, modelo)

    assert (guardada["consultas"], guardada["consultado"], guardada["recusas"]) == ([], None, [])


def test_opcoes_quase_iguais_pedem_consulta_antes(fila, contexto, monkeypatch):
    monkeypatch.setattr(analise, "DIFERENCA_PEQUENA", 1e9)
    modelo = Modelo(registrar(), consultar("investigar_causa"), registrar())

    guardada = Analises().analisar(fila[0], contexto, modelo)

    assert modelo.escolhas[0] == analise.SO_CONSULTAR
    assert "consultar_dados antes" in modelo.conversas[1][-1]["content"]
    assert len(guardada["consultas"]) == 1 and guardada["recusas"] == []  # cobrar a consulta não gasta uma tentativa


def test_as_consultas_acabam_e_a_ia_precisa_decidir(fila, contexto, longe):
    ruim = registrar(confianca="total")
    modelo = Modelo(consultar("investigar_causa"), consultar("inexistente"), ruim, ruim)

    guardada = Analises().analisar(fila[0], contexto, modelo)

    assert modelo.escolhas == ["required", "required", analise.SO_REGISTRAR, analise.SO_REGISTRAR]
    assert guardada["reprovada"] and len(modelo.conversas) == analise.MAXIMO_DE_CHAMADAS


def test_o_historico_do_cliente_nao_e_consultavel(fila, contexto, longe):
    assert "consultar_cliente" not in json.dumps(analise.montar_pedido(fila[0], "x", contexto.operacao))


def test_sem_rotas_ou_com_uma_opcao_nao_ha_o_que_consultar(fila, contexto):
    unica = replace(fila[0], opcoes=fila[0].opcoes[:1])

    assert len(analise.montar_pedido(fila[0], "x", None)[1]) == 1
    assert len(analise.montar_pedido(unica, "x", contexto.operacao)[1]) == 1
    assert len(analise.montar_pedido(fila[0], "x", contexto.operacao)[1]) == 2


def test_campo_escrito_dentro_do_texto_do_anterior_volta_ao_lugar(fila, contexto, longe):
    vazou = 'Reenviar resolve o problema.</justificativa>\n<parameter name="confianca">media'

    guardada = Analises().analisar(fila[0], contexto, Modelo(registrar(justificativa=vazou, confianca=None)))

    assert (guardada["confianca"], guardada["justificativa"]) == ("media", "Reenviar resolve o problema.")
    assert not guardada["recusas"]


def test_o_campo_do_lugar_certo_vale_mais_que_o_escrito_no_texto():
    campos = analise._separar_campos({"justificativa": 'Sim.<parameter name="confianca">alta</confianca>', "confianca": "baixa"})

    assert campos == {"justificativa": "Sim.", "confianca": "baixa"}


def test_lista_numerada_na_mensagem_nao_e_numero_inventado(fila, contexto, longe):
    lista = "Sobre o pedido T1, confirme:\n1. A separação.\n2. A embalagem.\n3) A saída.\n\nEquipe de Operações"
    mensagem = {"destinatario": "cd", "assunto": "Pedido T1", "texto": lista}
    inventado = {**mensagem, "texto": lista.replace("A saída.", "A saída dos 37 volumes.")}

    assert not Analises().analisar(fila[0], contexto, Modelo(registrar(mensagem=mensagem)))["recusas"]
    [recusa] = Analises().analisar(
        fila[0], contexto, Modelo(registrar(mensagem=inventado), registrar(mensagem=mensagem))
    )["recusas"]
    assert "37" in recusa and "número 3 " not in recusa


def test_pagamento_pendente_nao_diz_que_o_valor_foi_pago(criar_pedido):
    [pendente] = montar_fila([criar_pedido(order_id="T9", tipo="pagamento_pendente")])
    [outro] = montar_fila([criar_pedido(order_id="T9")])

    assert "Valor do pedido: R$" in analise.fatos(pendente) and "Valor pago" not in analise.fatos(pendente)
    assert "Valor pago: R$" in analise.fatos(outro)


def test_so_refaz_as_reprovadas_quando_pedido(fila, contexto, longe):
    analises = Analises()
    analises.analisar(fila[0], contexto, Modelo(registrar(confianca="?"), registrar(confianca="?")))

    assert analises.pendentes(fila, contexto) == [] and analises.pendentes(fila, contexto, reprovadas=True) == list(fila)
