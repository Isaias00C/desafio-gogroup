"""A análise da IA por pedido: a decisão conferida, as travas nas bordas e o que fica guardado.

Registros inventados e modelo falso.
"""

import json
from dataclasses import replace

import pytest

from agente import analise
from agente.provedores import FalhaDoModelo, LimiteAtingido
from agente.ritmo import Ritmo
from agente.validacao import validar_email
from repositories.analises_json import nome_do_arquivo
from repositories.execucoes_json import ArquivoDeExecucoes
from scripts.analisar_pedidos import analisar_lote, medir
from services import relatorio_analises, travas
from services.analises import Analises, Contexto, amostra, desfecho, fatos_do_caso, montar_contexto
from services.decisao import Decisao
from services.fila import Excecao, montar_fila
from services.pedidos import Cliente
from services.regras import Regras, interpretar
from services.risco import Opcao, Risco

REGRAS = Regras(
    limite_por_acao=60.0,
    teto_por_dia=5000.0,
    limite_reembolso=30.0,
    limite_valor_em_risco=150.0,
    lotes_bloqueados=frozenset({("APC-1067", "L2607-B")}),
    impressora_com_falha="IMP-02",
)


@pytest.fixture
def caso(criar_pedido):
    """Um caso com o risco, o custo e o valor recuperável escolhidos à mão."""

    def montar(acao="reenviar", custo=30.0, risco=100.0, recuperavel=50.0, **campos):
        pedido = criar_pedido(**campos)
        opcoes = (Opcao(acao, custo, recuperavel),)
        return Excecao(pedido, Risco(cancelamento=risco), opcoes, Decisao(acao, "regra", "x"), ordem_valor=1)

    return montar


def codigos(excecao, confianca="alta", textos=(), regras=REGRAS, ja_reenviado=False, gasto=0.0, acao=""):
    acao = excecao.decisao.acao if acao == "" else acao
    pegou = travas.aplicar(excecao, acao, confianca, textos, regras, ja_reenviado, gasto)
    return [t.codigo for t in pegou]


# Travas, nas bordas


@pytest.mark.parametrize(("risco", "esperado"), [(150.0, []), (150.01, ["risco_alto"])])
def test_valor_em_risco_acima_de_150_vai_para_pessoa_mesmo_em_mensagem(caso, risco, esperado):
    excecao = caso("confirmar_endereco", 9.0, risco, tipo="endereco_divergente", valor=20.0)
    assert codigos(excecao) == esperado


def test_o_limite_e_do_valor_em_risco_e_nao_do_valor_pago(caso):
    assert codigos(caso(risco=40.0, valor=900.0)) == []


@pytest.mark.parametrize(("custo", "esperado"), [(30.0, []), (30.01, ["reembolso_acima_do_limite"])])
def test_reembolso_automatico_so_ate_30(caso, custo, esperado):
    assert codigos(caso("reembolsar", custo)) == esperado


@pytest.mark.parametrize("acao", ["reenviar", "refazer_personalizacao"])
@pytest.mark.parametrize(("custo", "esperado"), [(60.0, []), (60.01, ["acima_do_limite"])])
def test_reenvio_e_refacao_automaticos_so_ate_60(caso, acao, custo, esperado):
    assert codigos(caso(acao, custo)) == esperado


@pytest.mark.parametrize(("gasto", "esperado"), [(4970.0, []), (4970.01, ["teto_do_dia"])])
@pytest.mark.parametrize("acao", ["reenviar", "reembolsar"])
def test_teto_do_dia_vale_para_tudo_que_gasta(caso, acao, gasto, esperado):
    assert codigos(caso(acao, 30.0), gasto=gasto) == esperado


def test_mensagem_nao_conta_no_teto(caso):
    assert codigos(caso("cobrar_transportadora", 0.0, tipo="rastreio_parado"), gasto=6000.0) == []


@pytest.mark.parametrize(
    ("campos", "argumentos", "esperado"),
    [
        ({}, {"confianca": "baixa"}, "confianca_baixa"),
        ({}, {"textos": ["O cliente citou o PROCON."]}, "mencao_juridica"),
        ({}, {"textos": ["ok", "Vai ao Reclame  Aqui."]}, "mencao_juridica"),
        ({}, {"textos": ["Falou com a advogada."]}, "mencao_juridica"),
        ({"status": "em_analise"}, {}, "em_analise"),
        ({"tipo": "vazamento_produto", "sku": "APC-1067", "lote": "L2607-B"}, {}, "lote_bloqueado"),
        ({"tipo": "atraso_entrega", "dias_atraso": 12}, {}, "so_atraso"),
        ({}, {"ja_reenviado": True}, "segundo_reenvio"),
        ({"recuperavel": 0.0}, {}, "custa_mais"),
    ],
)
def test_cada_protecao_manda_para_uma_pessoa(caso, campos, argumentos, esperado):
    assert codigos(caso(**campos), **argumentos) == [esperado]


def test_bordas_que_nao_travam(caso):
    assert codigos(caso(), confianca="media") == []


def test_atraso_longo_sem_valor_a_recuperar_fica_com_o_time(caso):
    excecao = caso("cobrar_transportadora", 0.0, recuperavel=0.0, tipo="rastreio_parado", dias_atraso=11)
    assert codigos(excecao) == ["atraso_longo_sem_valor"]


def test_resposta_reprovada_vai_para_uma_pessoa(caso):
    assert codigos(caso(), acao=None, confianca=None) == ["resposta_reprovada"]


def test_regras_invalidas_nao_deixam_nada_sair(caso):
    invalidas = Regras(problema="teste")
    for excecao in (caso(), caso("reembolsar", 1.0), caso("confirmar_endereco", 9.0, tipo="endereco_divergente")):
        assert codigos(excecao, regras=invalidas) == ["regras_indisponiveis"]


def test_a_tabela_de_limites_exige_os_dois_limites_novos():
    linhas = [
        "## Limites", "| Nome | Valor |", "| --- | --- |", "| limite_por_acao | R$ 60 |", "| teto_por_dia | R$ 5.000 |",
        "| lote_bloqueado | APC-1067 L2607-B |", "| impressora_com_falha | IMP-02 |",
        "| limite_reembolso | R$ 30 |", "| valor_em_risco_para_pessoa | R$ 150 |",
    ]
    assert interpretar("\n".join(linhas)) == REGRAS
    with pytest.raises(ValueError, match="valor_em_risco_para_pessoa"):
        interpretar("\n".join(linhas[:-1]))


# Decisão conferida


def resposta(**campos):
    decisao = {
        "alarme_falso": False,
        "diagnostico": "O pedido foi extraviado.",
        "acao": "reenviar",
        "justificativa": "Reenviar resolve o problema.",
        "confianca": "alta",
        "passar_para_pessoa": False,
        "motivo_para_pessoa": "",
        "mensagem": {
            "destinatario": "cd",
            "assunto": "Pedido T1",
            "texto": "Enviar de novo o produto do pedido T1 e confirmar quando sair.\n\nEquipe de Operações",
        },
        **campos,
    }
    return chamando("registrar_decisao", json.dumps(decisao, ensure_ascii=False))


def chamando(nome, argumentos):
    chamada = {"id": "c1", "type": "function", "function": {"name": nome, "arguments": argumentos}}
    return {
        "choices": [{"message": {"tool_calls": [chamada]}}],
        "usage": {"prompt_tokens": 900, "completion_tokens": 100, "total_tokens": 1000},
        "provedor": "groq",
        "modelo": "modelo-de-teste",
    }


class Modelo:
    def __init__(self, *respostas):
        self.respostas, self.recebidas = list(respostas), []

    def __call__(self, mensagens, ferramentas, escolha, tempo_limite):
        self.recebidas.append((json.loads(json.dumps(mensagens)), ferramentas))
        proxima = self.respostas.pop(0)
        if isinstance(proxima, Exception):
            raise proxima
        return proxima


@pytest.fixture
def fila(criar_pedido):
    pedidos = [
        criar_pedido(order_id="T1", customer_id="SEGREDO1", valor=80.0),
        criar_pedido(order_id="T2", customer_id="SEGREDO2", valor=900.0),
        criar_pedido(order_id="T3", customer_id="SEGREDO3", tipo="atraso_entrega", dias_atraso=0),
    ]
    return tuple(montar_fila(pedidos, regras=REGRAS))


@pytest.fixture
def contexto(fila):
    return montar_contexto(fila, REGRAS)


def por_id(fila):
    return {e.pedido.order_id: e for e in fila}


def test_uma_chamada_com_os_fatos_e_os_custos_e_so_as_opcoes_do_pedido(fila, contexto):
    modelo = Modelo(resposta())

    guardada = Analises().analisar(por_id(fila)["T1"], contexto, modelo)

    [(mensagens, [ferramenta])] = modelo.recebidas
    assert ferramenta["function"]["parameters"]["properties"]["acao"]["enum"] == ["reenviar", "reembolsar"]
    fatos = mensagens[1]["content"]
    assert "R$ 80,00" in fatos and "Custo R$ 29,20" in fatos and "valor em risco" in fatos
    assert "SEGREDO" not in json.dumps(modelo.recebidas)
    assert (guardada["acao"], guardada["reprovada"], guardada["concorda_com_regra"]) == ("reenviar", False, True)
    assert (guardada["provedor"], guardada["modelo"]) == ("groq", "modelo-de-teste")
    assert guardada["tokens"] == {"entrada": 900, "saida": 100}


def test_a_complexidade_vem_com_o_motivo_e_sem_nivel_valido_nao_leva_motivo(fila, contexto):
    com_motivo = resposta(complexidade="simples", motivo_da_complexidade="  Basta confirmar o endereço.  ")
    sem_nivel = resposta(complexidade="muito", motivo_da_complexidade="Qualquer coisa.")

    boa = Analises().analisar(por_id(fila)["T1"], contexto, Modelo(com_motivo))
    ruim = Analises().analisar(por_id(fila)["T1"], contexto, Modelo(sem_nivel))

    assert (boa["complexidade"], boa["motivo_da_complexidade"]) == ("simples", "Basta confirmar o endereço.")
    assert (ruim["complexidade"], ruim["motivo_da_complexidade"], ruim["reprovada"]) == (None, None, False)
    assert len(analise._limpa({**dict.fromkeys(analise.CAMPOS), "acao": "reenviar", "complexidade": "media",
                               "motivo_da_complexidade": "x" * 500})["motivo_da_complexidade"]) == analise.MAXIMO_DO_MOTIVO


def test_o_nivel_e_da_ia_e_o_codigo_so_desfaz_a_contradicao_com_os_sinais(fila, contexto):
    def nivel(**campos):
        modelo = Modelo(resposta(motivo_da_complexidade="x", **campos))
        return Analises().analisar(por_id(fila)["T1"], contexto, modelo)

    contradita = nivel(complexidade="simples", fatos_contraditorios=True)
    assert (contradita["complexidade"], contradita["complexidade_ajustada"]) == ("complexa", True)
    contato = nivel(complexidade="simples", precisa_contato_externo=True)
    assert (contato["complexidade"], contato["complexidade_ajustada"]) == ("media", True)
    # A IA pode pedir mais do que os sinais exigem, e sem sinais o nível dela vale.
    assert nivel(complexidade="complexa", precisa_contato_externo=True)["complexidade_ajustada"] is False
    sem_sinais = nivel(complexidade="media")
    assert (sem_sinais["complexidade"], sem_sinais["fatos_contraditorios"]) == ("media", None)


def test_a_correcao_diz_qual_campo_veio_errado():
    erros = validar_analise_com({"confianca": ""})
    assert any("confianca veio vazio" in e and "alta" in e for e in erros)
    assert any("veio como 'tanto'" in e for e in validar_analise_com({"confianca": "tanto"}))


def validar_analise_com(campos):
    from agente.validacao import validar_analise

    return validar_analise(campos, None, ["reenviar"], "", {})


def test_as_excecoes_do_cliente_nao_contam_na_complexidade_e_o_motivo_e_pedido():
    assert "motivo_da_complexidade" in analise.CAMPOS
    assert "exceções abertas" not in analise.INSTRUCOES
    assert analise.VERSAO >= 2


def test_os_fatos_nao_levam_as_excecoes_abertas_do_cliente(fila, contexto):
    texto = fatos_do_caso(por_id(fila)["T1"], contexto)

    assert "xceções abertas" not in texto and "Cliente:" in texto


def test_resposta_errada_ganha_uma_segunda_chance(fila, contexto):
    modelo = Modelo(resposta(diagnostico="O pedido custou R$ 999,00."), resposta())

    guardada = Analises().analisar(por_id(fila)["T1"], contexto, modelo)

    assert not guardada["reprovada"] and "999" in guardada["recusas"][0]
    assert "Recusado" in modelo.recebidas[1][0][-1]["content"]


@pytest.mark.parametrize(
    "ruim",
    [
        resposta(acao="encerrar_alarme_falso"),
        resposta(alarme_falso=True),
        resposta(confianca="total"),
        resposta(mensagem=None),
        resposta(mensagem={"destinatario": "cliente", "assunto": "Pedido T1", "texto": "Olá."}),
        chamando("outra", "{}"),
        chamando("registrar_decisao", "isto não é JSON"),
    ],
)
def test_reprovada_duas_vezes_fica_sem_decisao_e_vai_para_pessoa(fila, contexto, ruim):
    analises = Analises()

    analises.analisar(por_id(fila)["T1"], contexto, Modelo(ruim, ruim))
    [(_, final)] = analises.fechar(fila, contexto)

    assert (final["reprovada"], final["acao"], len(final["recusas"])) == (True, None, 2)
    assert (final["resultado"], final["barrado_por"]) == ("barrado", "conferencia")
    assert "resposta_reprovada" in [t["codigo"] for t in final["travas"]]


def test_alarme_falso_encerra_sem_mensagem(fila, contexto):
    analises = Analises()
    encerrar = resposta(
        alarme_falso=True, acao="encerrar_alarme_falso", diagnostico="Não há atraso.", mensagem=None
    )

    analises.analisar(por_id(fila)["T3"], contexto, Modelo(encerrar))
    [(_, final)] = analises.fechar(fila, contexto)

    assert (final["mensagem"], final["resultado"], final["como"]) == (None, "executado", "encerramento")


def test_reembolso_pode_dizer_que_vai_reembolsar_e_mais_nada(fila, contexto):
    def email(texto):
        return {"destinatario": "cliente", "assunto": "Pedido T1", "texto": f"{texto}\n\nEquipe Marca Teste"}

    bom = email("Olá. Desculpe pelo problema no pedido T1. O valor do pedido será reembolsado.")
    promessa = email("Olá. O pedido T1 será reembolsado e você ganha um cupom.")
    mudo = email("Olá. Desculpe pelo problema no pedido T1.")
    decisao = {"acao": "reembolsar", "justificativa": "Devolver o valor resolve."}

    def recusas(mensagem):
        modelo = Modelo(resposta(**decisao, mensagem=mensagem), resposta(**decisao, mensagem=bom))
        return Analises().analisar(por_id(fila)["T1"], contexto, modelo)["recusas"]

    assert recusas(bom) == []
    assert "cupom" in recusas(promessa)[0]
    assert "reembolso" in recusas(mudo)[0]


@pytest.mark.parametrize(
    ("frase", "recusada"),
    [
        ("O rastreio está parado desde 04/09/2026.", True),
        ("O rastreio parou desde o dia 4.", True),
        ("O pedido está parado há 25 dias úteis.", True),
        ("A carga está parada no mesmo ponto há mais de uma semana.", True),
        ("O pacote segue sem avanço desde 04/09/2026.", True),
        ("Desde 04/09/2026 o rastreio está parado.", True),
        ("Há vários dias o rastreio não avança.", True),
        ("O pedido está atrasado desde 08/09/2026.", False),
        ("O pedido está atrasado desde 08/09/2026 e o rastreio parado.", False),
        ("O rastreio parado deixa o pedido atrasado desde 08/09/2026.", False),
        ("O rastreio está parado e há dados que não conferem.", False),
        ("Informem se está parado e desde quando.", False),
    ],
)
def test_nao_se_diz_desde_quando_esta_parado(criar_pedido, frase, recusada):
    pedido = criar_pedido(order_id="GC0000009", tipo="rastreio_parado", dias_atraso=25)
    email = {"destinatario": "transportadora", "assunto": "Pedido GC0000009", "texto": (
        f"Sobre o pedido GC0000009: {frase} Informem a localização atual.\n\nEquipe de Operações"
    )}
    fatos = "Pedido GC0000009. 25 dias úteis. 04/09/2026. 08/09/2026. O dia 4."

    erros = validar_email(email, "cobrar_transportadora", "transportadora", pedido, fatos)

    assert any("desde quando" in erro for erro in erros) is recusada


def test_o_diagnostico_tambem_nao_diz_desde_quando(fila, contexto):
    modelo = Modelo(resposta(justificativa="O pedido está parado desde 10/09/2026."), resposta())

    guardada = Analises().analisar(por_id(fila)["T1"], contexto, modelo)

    assert "desde quando" in guardada["recusas"][0]


# Desfecho, guardado e lote


def test_o_desfecho_separa_os_valores_e_diz_quem_barrou(fila, contexto):
    excecao = por_id(fila)["T1"]
    guardada = {"acao": "reenviar", "confianca": "baixa", "mensagem": None}

    final = desfecho(excecao, guardada, contexto, 0.0)

    assert (final["resultado"], final["barrado_por"], final["como"]) == ("barrado", "ia", None)
    assert final["valor_em_risco"] == excecao.risco.total
    assert final["valor_recuperavel"] == excecao.opcoes[0].valor_recuperavel
    [trava] = final["travas"]
    assert trava["codigo"] == "confianca_baixa" and trava["rotulo"]
    assert set(trava) == {"codigo", "rotulo", "valor", "limite"}


def test_o_teto_soma_na_ordem_da_fila(fila, contexto):
    baratos = [replace(e, ordem_valor=i, pedido=replace(e.pedido, order_id=f"T{i}")) for i, e in
               enumerate([por_id(fila)["T1"]] * 3, start=1)]
    curto = replace(contexto, regras=replace(REGRAS, teto_por_dia=60.0))  # cabem dois de R$ 29,20
    analises = Analises()
    for e in reversed(baratos):
        texto = f"Enviar de novo o produto do pedido {e.pedido.order_id}."
        mensagem = {"destinatario": "cd", "assunto": f"Pedido {e.pedido.order_id}", "texto": texto}
        analises.analisar(e, curto, Modelo(resposta(mensagem=mensagem)))

    finais = analises.fechar(baratos, curto)

    assert [(e.pedido.order_id, g["resultado"]) for e, g in finais] == [
        ("T1", "executado"), ("T2", "executado"), ("T3", "barrado")
    ]
    assert finais[2][1]["travas"][0]["codigo"] == "teto_do_dia"
    assert analises.fechar(baratos, curto) == finais


def test_o_que_ja_foi_reenviado_nao_sai_de_novo(fila):
    ArquivoDeExecucoes(2).guardar("T1", {"versao": 2, "acao": "reenviar", "resultado": "enviado"})

    contexto = montar_contexto(fila, REGRAS)

    assert contexto.ja_reenviados == {"T1"}


def test_o_lote_para_na_cota_registra_a_falha_e_depois_refaz_so_o_que_falta(fila, contexto, capsys):
    analises = Analises()
    casos = [por_id(fila)["T1"], por_id(fila)["T2"]]
    modelo = Modelo(resposta(), LimiteAtingido(None, diario=True))

    feitos, parada = analisar_lote(casos, analises, contexto, Ritmo(10, conversar=modelo))

    assert feitos == 1 and isinstance(parada, LimiteAtingido)
    assert "Parou antes do fim: a cota do dia acabou." in capsys.readouterr().out

    falha = analises.falhas()["T2"]
    assert (falha["resultado"], falha["barrado_por"], falha["erro"]) == ("falhou", "cota", "LimiteAtingido")
    assert [e.pedido.order_id for e in analises.pendentes(casos, contexto)] == ["T2"]
    assert len(analises.fechar(fila, contexto)) == 1


def test_o_lote_separa_falha_de_cota(fila, contexto):
    analises = Analises()
    analisar_lote([por_id(fila)["T1"]], analises, contexto, Ritmo(2, conversar=Modelo(FalhaDoModelo())))
    assert analises.falhas()["T1"]["barrado_por"] == "falha"


def test_mudou_o_pedido_a_analise_deixa_de_valer(fila, contexto):
    analises = Analises()
    excecao = por_id(fila)["T1"]
    analises.analisar(excecao, contexto, Modelo(resposta()))

    mudou = replace(excecao, pedido=replace(excecao.pedido, status="em_analise"))

    assert analises.pendentes([excecao], contexto) == []
    assert analises.pendentes([mudou], contexto) == [mudou]


def test_o_rotulo_separa_os_arquivos(fila, contexto, tmp_path):
    Analises("haiku").analisar(por_id(fila)["T1"], contexto, Modelo(resposta()))

    assert (tmp_path / nome_do_arquivo("haiku")).exists()
    assert Analises().pendentes([por_id(fila)["T1"]], contexto) != []


def test_a_amostra_e_sempre_a_mesma_e_a_menor_e_o_comeco_da_maior(criar_pedido):
    tipos = ["extravio", "item_faltante", "pagamento_pendente", "endereco_divergente", "atraso_entrega"]
    pedidos = [
        criar_pedido(
            order_id=f"T{i}", customer_id=f"C{i}", tipo=tipos[i % 5], valor=40.0 + 97 * (i % 11),
            qtd_itens=1 + i % 3, cliente=Cliente(2, 200.0 + 300 * (i % 7)),
        )
        for i in range(60)
    ]
    fila = montar_fila(pedidos, regras=REGRAS)
    contexto = Contexto(REGRAS)

    vinte = [e.pedido.order_id for e in amostra(fila, 20, contexto)]

    assert vinte == [e.pedido.order_id for e in amostra(list(reversed(fila)), 20, contexto)]
    assert vinte[:8] == [e.pedido.order_id for e in amostra(fila, 8, contexto)]
    assert len(set(vinte)) == 20
    escolhidos = amostra(fila, 20, contexto)
    assert {e.pedido.tipo for e in escolhidos} == set(tipos)
    assert any(e.risco.total > 150 for e in escolhidos) and any(e.risco.total <= 150 for e in escolhidos)
    assert len(amostra(fila, 500, contexto)) == 60


def test_medir_nao_chama_o_modelo(fila, contexto):
    linhas = medir(list(fila), contexto)
    assert linhas[0].startswith("3 casos") and "Cabe num dia" in linhas[2]


def test_o_relatorio_traz_o_resumo_e_os_campos_de_conferencia(fila, contexto):
    analises = Analises()
    analises.analisar(por_id(fila)["T1"], contexto, Modelo(resposta()))

    texto = relatorio_analises.montar(analises.fechar(fila, contexto), falhas=0)

    assert "### T1" in texto and "Conferência manual" in texto and "Analisados: 1" in texto
    assert "com duas ou mais opções: 1 de 1" in texto


def test_os_fatos_de_uma_refacao_pedem_outra_impressora(criar_pedido):
    [excecao] = montar_fila([criar_pedido(tipo="falha_personalizacao", maquina="IMP-02")], regras=REGRAS)

    assert "não da IMP-02" in fatos_do_caso(excecao, Contexto(REGRAS))
    assert analise.DESTINATARIO["refazer_personalizacao"] == "cd"
