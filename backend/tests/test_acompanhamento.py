"""Casos, travas, simulação, leituras da IA e redação do briefing. Tudo com registros inventados."""

import json
from datetime import date

import pytest

from agente import leituras as agente_leituras
from repositories import leituras_json
from scripts import gerar_leituras
from services import briefing, casos, leituras, simulacao
from services.casos import Caso
from services.fila import montar_fila
from services.premissas import MENSAGENS_POR_CASO, PESOS_DAS_RESPOSTAS

QUINTA = date(2026, 10, 1)


def caso(tipo="transportadora", **campos):
    return Caso("T1", tipo, **{"prometida": date(2026, 9, 29), "entregue": False, "vence": 1, **campos})


def leitura(passo, lido="outro", informacao="", confianca="alta", **campos):
    return {"passo": passo, "leitura": lido, "informacao": informacao, "confianca": confianca, **campos}


@pytest.mark.parametrize(
    ("acao", "tipo", "esperado"),
    [
        ("cobrar_transportadora", "rastreio_parado", "transportadora"),
        ("confirmar_endereco", "endereco_divergente", "endereco"),
        ("lembrar_pagamento", "pagamento_pendente", "pagamento"),
        ("avisar_cliente", "ruptura_pos_venda", "sem_estoque"),
        ("avisar_cliente", "atraso_entrega", "atraso_entregue"),
    ],
)
def test_tipo_do_caso(acao, tipo, esperado):
    assert casos.tipo_do_caso(acao, tipo) == esperado


@pytest.mark.parametrize(
    ("tipo", "estado", "encerramento"),
    [
        ("endereco", "com_pessoa", None),
        ("sem_estoque", "com_pessoa", None),
        ("atraso_entregue", "encerrado", "sem_resposta"),
        ("pagamento", "encerrado", "nao_pago"),
        ("transportadora", "com_pessoa", None),  # atraso curto
    ],
)
def test_sem_resposta_insiste_ate_o_limite_do_tipo(tipo, estado, encerramento):
    aberto = caso(tipo)
    insistencias = casos.PRAZO_E_MENSAGENS[tipo][1] - 1

    for dia in range(1, insistencias + 2):
        casos.vencer_prazo(aberto, dia, QUINTA)

    assert [passo for _, passo in aberto.historico][:-1] == ["insistir"] * insistencias
    assert (aberto.estado, aberto.motivo_encerramento) == (estado, encerramento)


@pytest.mark.parametrize(
    ("prometida", "estado"),
    [
        # Até 01/10, contando o fim de semana: 10 dias úteis não passam da faixa; 11 passam.
        (date(2026, 9, 17), "com_pessoa"),
        (date(2026, 9, 16), "aguardando_aprovacao"),
    ],
)
def test_transportadora_muda_propoe_reenvio_so_no_atraso_longo(prometida, estado):
    aberto = caso(prometida=prometida, tentativas=2, mensagens=2)

    casos.vencer_prazo(aberto, 1, QUINTA)

    assert aberto.estado == estado
    assert aberto.proposta == ("reenviar" if estado == "aguardando_aprovacao" else None)


@pytest.mark.parametrize(
    ("resposta", "lida", "motivo", "pela_ia"),
    [
        ("Vou ao Procon.", leitura("responder", "endereco_incompleto"), casos.AMEACA, False),
        ("Chamei meu advogado.", leitura("encerrar"), casos.AMEACA, False),
        ("Vou no Reclame  Aqui.", None, casos.AMEACA, False),
        ("Oi", None, casos.SEM_LEITURA, False),
        ("Oi", leitura("responder", "endereco_incompleto", confianca="baixa"), casos.SEM_CERTEZA, True),
        ("Oi", leitura("escalar", "outro"), casos.PASSOU_ADIANTE, True),
        ("Oi", leitura("aguardar_entrega", "outro", "Oi"), casos.FORA_DA_POLITICA, True),  # não é desse tipo de caso
        ("Oi", leitura("encerrar", "satisfeito"), casos.SEM_CONFIRMACAO, True),
        ("Oi", leitura("propor_aprovacao", "outro", acao_proposta="nenhuma"), casos.FORA_DA_POLITICA, True),
        ("Já paguei.", leitura("responder", "diz_que_pagou"), casos.PEDE_DECISAO, True),
        ("Oi", leitura("responder", "reclamacao_grave"), casos.PEDE_DECISAO, True),
        ("Oi", leitura("propor_aprovacao", "ordem_ao_sistema", acao_proposta="reembolsar"), casos.TENTA_MANDAR, True),
        ("Rua A, 1", leitura("repassar", "informou_endereco", "Rua B, 2"), casos.NAO_CONFERE, True),
        ("Rua A, 1", leitura("repassar", "informou_endereco"), casos.NAO_CONFERE, True),
    ],
)
def test_travas_passam_para_uma_pessoa(resposta, lida, motivo, pela_ia):
    aberto = caso("endereco")

    assert casos.aplicar_resposta(aberto, resposta, lida, 1) is pela_ia
    assert (aberto.estado, aberto.motivo_da_pessoa) == ("com_pessoa", motivo)
    assert aberto.mensagens == 1


# O que o caso faz com cada passo da IA quando nenhuma trava o barra.
EFEITO = {
    "responder": "aguardando_resposta", "repassar": "aguardando_entrega", "aguardar_entrega": "aguardando_entrega",
    "propor_aprovacao": "aguardando_aprovacao", "escalar": "com_pessoa", "encerrar": "com_pessoa",
}


@pytest.mark.parametrize("tipo", agente_leituras.PASSOS_DA_LEITURA)
def test_quem_decide_o_passo_e_a_ia_e_o_codigo_so_barra(tipo):
    for lido in agente_leituras.LIDO:
        for passo in agente_leituras.PASSOS_DA_LEITURA[tipo]:
            aberto = caso(tipo)

            casos.aplicar_resposta(aberto, "Oi", leitura(passo, lido, "Oi", acao_proposta="reembolsar"), 1)

            if lido in casos.SEMPRE_DE_PESSOA:
                esperado = "com_pessoa"
            elif passo == "encerrar" and (tipo, lido) in casos.CONFIRMACOES:
                esperado = "encerrado"
            elif tipo == "transportadora" and lido in casos.PROBLEMA_DE_ENDERECO and passo in ("repassar", "aguardar_entrega"):
                esperado = "aguardando_resposta"  # agora quem precisa responder é o cliente
            else:
                esperado = EFEITO[passo]
            assert aberto.estado == esperado, (tipo, lido, passo)


def test_nenhum_passo_da_ia_gasta_dinheiro_sem_aprovacao_fora_do_extravio_confirmado():
    for tipo, passos in agente_leituras.PASSOS_DA_LEITURA.items():
        for lido in agente_leituras.LIDO:
            for passo in passos:
                for acao in ("reenviar", "reembolsar", "nenhuma", None):
                    aberto = caso(tipo, impedimento=None)  # as regras deixariam o reenvio sair
                    casos.aplicar_resposta(aberto, "Oi", leitura(passo, lido, "Oi", acao_proposta=acao), 1)
                    if aberto.estado == "aguardando_teto":
                        assert (tipo, lido, passo, acao) == ("transportadora", "extraviado", "propor_aprovacao", "reenviar")


def test_sem_estoque_nao_se_propoe_reenvio():
    aberto = caso("sem_estoque")

    casos.aplicar_resposta(aberto, "Oi", leitura("propor_aprovacao", "quer_outro_produto", acao_proposta="reenviar"), 1)

    assert (aberto.estado, aberto.proposta) == ("com_pessoa", None)


def test_proposta_que_gasta_dinheiro_so_espera_aprovacao():
    aberto = caso("sem_estoque")

    casos.aplicar_resposta(aberto, "Quero o dinheiro.", leitura("propor_aprovacao", "quer_cancelar", acao_proposta="reembolsar"), 2)

    assert (aberto.estado, aberto.proposta, aberto.motivo_encerramento) == ("aguardando_aprovacao", "reembolsar", None)
    assert aberto.motivo_da_pessoa == casos.MOTIVO_DA_PROPOSTA["reembolsar"]
    assert aberto.historico == [(2, "propor_aprovacao")]


@pytest.mark.parametrize(
    ("tipo", "lido", "motivo"),
    [
        ("transportadora", "confirmou_entrega", "resolvido"),
        ("atraso_entregue", "satisfeito", "resolvido"),
        ("pagamento", "desistiu", "nao_pago"),
    ],
)
def test_encerra_so_com_confirmacao(tipo, lido, motivo):
    aberto = caso(tipo)

    casos.aplicar_resposta(aberto, "Oi", leitura("encerrar", lido), 1)

    assert (aberto.estado, aberto.motivo_encerramento) == ("encerrado", motivo)


def test_endereco_repassado_espera_a_entrega_e_so_ela_resolve():
    aberto = caso("endereco")

    casos.aplicar_resposta(aberto, "Rua A, 1", leitura("repassar", "informou_endereco", "Rua A, 1"), 1)

    assert (aberto.estado, aberto.vence, aberto.mensagens) == ("aguardando_entrega", 4, 2)
    assert aberto.motivo_encerramento is None
    casos.confirmar_entrega(aberto, True, 4)
    assert (aberto.estado, aberto.motivo_encerramento) == ("encerrado", "resolvido")


def test_entrega_que_falha_cobra_a_transportadora_de_novo():
    aberto = caso("endereco", estado="aguardando_entrega", mensagens=2)

    casos.confirmar_entrega(aberto, False, 4)

    assert (aberto.tipo, aberto.estado, aberto.vence, aberto.mensagens) == ("transportadora", "aguardando_resposta", 5, 3)


def test_problema_de_endereco_na_transportadora_passa_a_esperar_o_cliente():
    aberto = caso()

    casos.aplicar_resposta(aberto, "Endereço errado.", leitura("responder", "problema_no_endereco"), 1)

    assert (aberto.tipo, aberto.estado, aberto.vence) == ("endereco", "aguardando_resposta", 3)


def test_nao_passa_de_quatro_mensagens_por_caso():
    aberto = caso()

    for dia in range(1, 8):
        if aberto.estado == "aguardando_resposta":
            casos.aplicar_resposta(aberto, "Verificando.", leitura("responder", "sem_informacao"), dia)

    assert (aberto.mensagens, aberto.estado) == (MENSAGENS_POR_CASO, "com_pessoa")
    assert aberto.motivo_da_pessoa == casos.LIMITE_DE_MENSAGENS


@pytest.fixture
def fila(criar_pedido):
    tipos = ["rastreio_parado", "endereco_divergente", "pagamento_pendente", "ruptura_pos_venda"]
    pedidos = [
        criar_pedido(order_id=f"T{n}{m}", customer_id=f"C{n}{m}", tipo=tipo, dias_atraso=3, valor=300.0)
        for n, tipo in enumerate(tipos)
        for m in range(10)
    ]
    pedidos.append(criar_pedido(order_id="ESPERA", customer_id="E", tipo="endereco_divergente",
                                status="aguardando_cliente", valor=300.0))
    return tuple(montar_fila(pedidos))


def leituras_de_teste():
    """Uma leitura certa para cada resposta, com o passo esperado do catálogo."""
    return {
        f"{tipo}/{codigo}": leitura(resposta.esperado, resposta.lido or "outro", resposta.texto,
                                    acao_proposta=resposta.acao_esperada)
        for tipo, respostas in simulacao.CATALOGO.items()
        for codigo, resposta in respostas.items()
    }


def test_abre_caso_para_o_que_saiu_e_para_o_que_ja_esperava(fila):
    abertos = {c.order_id: c for c in simulacao.abrir_casos(fila)}

    assert len(abertos) == 41
    assert abertos["ESPERA"].vence == 1  # já esperava: vence no primeiro dia
    assert abertos["T10"].vence == 2  # endereço enviado hoje


def test_simulacao_e_sempre_igual_e_os_estados_fecham(fila):
    primeira = simulacao.simular(fila, leituras_de_teste())

    assert primeira == simulacao.simular(tuple(reversed(fila)), leituras_de_teste()) | {
        "precisam_de_pessoa": primeira["precisam_de_pessoa"],
        "atendidos_pelo_agente": primeira["atendidos_pelo_agente"],
    }
    assert primeira == simulacao.simular(fila, leituras_de_teste())
    for dia in primeira["dias"]:
        assert sum(dia[estado] for estado in casos.ESTADOS) == 41
    encerrados = sum(m["quantidade"] for m in primeira["encerrados_por_motivo"])
    assert encerrados == primeira["dias"][-1]["encerrado"] > 0
    assert primeira["leituras"]["por_ia"] > 0 and primeira["leituras"]["por_regra"] > 0


def test_relogio_pula_fim_de_semana_e_feriado(fila):
    datas = [d["data"] for d in simulacao.simular(fila, {})["dias"]]

    assert datas[:5] == ["2026-09-30", "2026-10-01", "2026-10-02", "2026-10-05", "2026-10-06"]
    assert "2026-10-12" not in datas and datas[8] == "2026-10-13"


def test_sem_leitura_toda_resposta_vai_para_uma_pessoa_e_conta_como_regra(fila):
    resultado = simulacao.simular(fila, {})

    assert resultado["leituras"]["por_ia"] == 0
    passos = {p["codigo"]: p["quantidade"] for p in resultado["passos_do_agente"]}
    assert passos["escalar"] > 0 and passos["responder"] == passos["repassar"] == 0


def test_lista_de_pessoa_traz_aprovar_primeiro_e_respeita_a_fila(fila):
    itens = simulacao.simular(fila, leituras_de_teste())["precisam_de_pessoa"]
    posicao = {e.pedido.order_id: e.posicao for e in fila}
    ordem = [(i["tipo"] != "aprovar", posicao[i["order_id"]]) for i in itens]

    assert {i["tipo"] for i in itens} == {"aprovar", "assumir"}
    assert ordem == sorted(ordem)
    assert all(i["motivo"] and 1 <= i["desde_dia"] <= 10 for i in itens)
    assert all(i["acao"] in ("reenviar", "reembolsar") for i in itens if i["tipo"] == "aprovar")


def test_pesos_cobrem_o_catalogo_e_somam_100():
    for tipo, respostas in simulacao.CATALOGO.items():
        assert set(respostas) == set(PESOS_DAS_RESPOSTAS[tipo]) - {"silencio"}
        assert sum(PESOS_DAS_RESPOSTAS[tipo].values()) == 100
    assert simulacao.escolher_resposta("pagamento", 0.0) == "ja_pagou"
    assert simulacao.escolher_resposta("pagamento", 0.999) == "silencio"


def test_modelo_nao_ve_o_passo_esperado_nem_dado_de_pedido():
    for tipo, codigo in leituras.combinacoes():
        lido = json.dumps(agente_leituras.montar_mensagens(tipo, codigo), ensure_ascii=False)
        assert simulacao.CATALOGO[tipo][codigo].texto in lido.replace("\\n", "\n")
        assert "esperado" not in lido and "R$" not in lido


def test_mede_o_passo_do_modelo_e_o_que_o_caso_faz_depois_das_travas():
    exagerada = leitura("encerrar", "sem_informacao")

    assert leituras.leu_certo("transportadora", "resposta_vaga", exagerada)
    assert not leituras.acertou("transportadora", "resposta_vaga", exagerada["passo"], None)
    assert leituras.passo_do_caso("transportadora", "resposta_vaga", exagerada) == ("escalar", None)
    certa = leitura("propor_aprovacao", "extraviado", acao_proposta="reenviar")
    assert leituras.acertou("transportadora", "extraviado", *leituras.passo_do_caso("transportadora", "extraviado", certa))


def test_leitura_fora_do_formato_e_recusada():
    boa = {"leitura": "outro", "passo": "escalar", "motivo": "x", "confianca": "alta", "informacao": ""}

    assert agente_leituras.conferir("pagamento", json.dumps(boa)) == boa
    for ruim in ({"passo": "aguardar_entrega"}, {"confianca": "total"}, {"leitura": "x"}, {"motivo": None}):
        assert agente_leituras.conferir("pagamento", json.dumps({**boa, **ruim})) is None
    assert agente_leituras.conferir("pagamento", "{quebrado") is None
    reenvio = json.dumps({**boa, "passo": "propor_aprovacao", "acao_proposta": "reenviar"})
    assert agente_leituras.conferir("transportadora", reenvio)
    assert agente_leituras.conferir("sem_estoque", reenvio) is None  # sem estoque, não há o que reenviar


def test_leitura_de_texto_antigo_deixa_de_valer():
    atual = {"entrada": agente_leituras.assinatura("pagamento", "desistiu"), "passo": "encerrar"}

    assert leituras.vigentes({"pagamento/desistiu": atual}) == {"pagamento/desistiu": atual}
    assert leituras.vigentes({"pagamento/desistiu": {**atual, "entrada": "antiga"}}) == {}


def test_leituras_guardadas_no_repositorio_estao_completas_e_validas():
    guardadas = leituras.carregar_leituras()

    assert len(guardadas) == len(leituras.combinacoes())
    for chave, guardada in guardadas.items():
        assert agente_leituras.conferir(chave.split("/")[0], json.dumps(guardada))


def test_script_de_leituras_nao_repete_o_que_ja_foi_gerado(monkeypatch, tmp_path, capsys):
    arquivo = tmp_path / "leituras.json"
    monkeypatch.setattr(leituras_json, "ARQUIVO", arquivo)
    monkeypatch.setattr(leituras_json, "ler_arquivo", lambda caminho=arquivo: (
        json.loads(arquivo.read_text(encoding="utf-8"))["leituras"] if arquivo.exists() else {}
    ))
    monkeypatch.setattr(gerar_leituras, "carregar_env", lambda: None)
    pedidas = []

    def pedir(ritmo, tipo, codigo):
        pedidas.append((tipo, codigo))
        return {"leitura": "outro", "passo": "escalar", "motivo": "x", "confianca": "alta", "informacao": ""}

    monkeypatch.setattr(gerar_leituras, "pedir_leitura", pedir)
    gerar_leituras.main()
    gerar_leituras.main()

    assert pedidas == leituras.combinacoes()
    saida = capsys.readouterr().out
    for medida in ("leitura", "passo do modelo", "passo com as travas"):
        assert f"Acertos ({medida}): " in saida


BASE = {
    "gerado_em": "2026-01-01T00:00:00Z",
    "autor": "regra",
    "gestao": [{"pergunta": "P1", "resposta": "São 1.200 casos e R$ 3.500,00, em envio simulado."}],
    "operador": [{"pergunta": "P2", "resposta": "10 para aprovar."}],
}


def redacao(gestao, operador="Aprove 10."):
    return {"sobre": briefing.textos(BASE), "gerado_em": "2026-02-02T00:00:00Z",
            "gestao": [gestao], "operador": [operador]}


def test_redacao_da_ia_entra_quando_os_numeros_conferem():
    final = briefing.aplicar_redacao(BASE, redacao("Há 1.200 casos, R$ 3.500,00. O envio é simulado."))

    assert (final["autor"], final["gerado_em"]) == ("ia", "2026-02-02T00:00:00Z")
    assert final["operador"] == [{"pergunta": "P2", "resposta": "Aprove 10."}]


@pytest.mark.parametrize(
    "gestao",
    [
        "Há 1.200 casos, envio simulado.",  # sumiu um número
        "Há 1200 casos e R$ 3.500,00, envio simulado.",  # escrito de outro jeito
        "Há 1.200 casos e R$ 3.500,00, envio simulado, 5 urgentes.",  # número novo
        "Há 1.200 casos e 3.500,00, envio simulado.",  # perdeu o R$
        "Há 1.200 casos e R$ 3.500,00 enviados.",  # deixou de dizer que é simulado
        "",
    ],
)
def test_redacao_da_ia_com_problema_fica_de_fora(gestao):
    assert briefing.aplicar_redacao(BASE, redacao(gestao)) is BASE


def test_redacao_de_outro_texto_fica_de_fora():
    certa = redacao("Há 1.200 casos, R$ 3.500,00. O envio é simulado.")
    outra = {**certa, "sobre": {**certa["sobre"], "operador": ["10 para tratar."]}}

    assert briefing.aplicar_redacao(BASE, outra) is BASE
    assert briefing.aplicar_redacao(BASE, {**certa, "sobre": None, "entrada": "formato antigo"}) is BASE
    assert briefing.aplicar_redacao(BASE, None) is BASE


def _com_numeros(gestao):
    return {**BASE, "gestao": [{"pergunta": "P1", "resposta": gestao}]}


def test_quando_so_os_numeros_mudam_a_redacao_continua_com_os_de_hoje():
    hoje = _com_numeros("São 1.150 casos e R$ 990,50, em envio simulado.")

    final = briefing.aplicar_redacao(hoje, redacao("Há R$ 3.500,00 em 1.200 casos. O envio é simulado."))

    assert final["autor"] == "ia"
    assert final["gestao"][0]["resposta"] == "Há R$ 990,50 em 1.150 casos. O envio é simulado."


def test_numero_repetido_que_se_separa_nao_e_adivinhado():
    antes, hoje = _com_numeros("São 10 casos, 10 urgentes."), _com_numeros("São 12 casos, 9 urgentes.")
    guardada = {**redacao("Há 10 casos e 10 urgentes."), "sobre": briefing.textos(antes)}

    assert briefing.aplicar_redacao(antes, guardada)["autor"] == "ia"
    assert briefing.aplicar_redacao(hoje, guardada) is hoje


def test_so_com_o_envio_inicial_o_caso_nao_tem_passo(fila, monkeypatch):
    monkeypatch.setattr(simulacao, "DIAS_SIMULADOS", 0)

    itens = simulacao.simular(fila, {})["atendidos_pelo_agente"]

    assert [i["order_id"] for i in itens] == [c.order_id for c in simulacao.abrir_casos(fila)]
    assert {(i["estado"], i["situacao_rotulo"], i["ultimo_passo_rotulo"], i["leitura"]) for i in itens} == {
        ("aguardando_resposta", "Aguardando resposta", None, "regra")
    }


@pytest.mark.parametrize(
    ("resposta", "situacoes", "autor"),
    [
        ("desistiu", ["Não pago"], "ia"),  # a leitura da IA encerrou o caso
        (simulacao.SILENCIO, ["Não pago", "Sem resposta"], "regra"),  # o prazo venceu sem leitura nenhuma
    ],
)
def test_caso_encerrado_mostra_o_motivo_e_quem_leu(monkeypatch, resposta, situacoes, autor):
    abertos = [caso("pagamento")] + ([caso("atraso_entregue", entregue=True)] if len(situacoes) > 1 else [])
    monkeypatch.setattr(simulacao, "abrir_casos", lambda _: abertos)
    monkeypatch.setattr(simulacao, "escolher_resposta", lambda *_: resposta)

    itens = simulacao.simular((), leituras_de_teste(), teto=0)["atendidos_pelo_agente"]

    assert [i["situacao_rotulo"] for i in itens] == situacoes
    assert {(i["estado"], i["ultimo_passo_rotulo"], i["leitura"]) for i in itens} == {
        ("encerrado", "Encerrou o caso", autor)
    }


@pytest.mark.parametrize(
    ("campos", "acao", "situacao"),
    [
        ({"estado": "aguardando_teto"}, "reenviar", "Aguardando o teto do dia"),
        ({"estado": "aguardando_entrega", "historico": [(2, "reenviar")]}, "reenviar", "Aguardando entrega"),
        ({"estado": "encerrado", "motivo_encerramento": "reenviado"}, "reenviar", "Reenviado"),
        ({"estado": "aguardando_resposta", "historico": [(2, "insistir")]}, "cobrar_transportadora",
         "Aguardando resposta"),
    ],
)
def test_acao_e_situacao_de_quem_o_agente_atende(monkeypatch, campos, acao, situacao):
    monkeypatch.setattr(simulacao, "abrir_casos", lambda _: [caso(**campos)])
    monkeypatch.setattr(simulacao, "DIAS_SIMULADOS", 0)

    [item] = simulacao.simular((), {}, teto=0)["atendidos_pelo_agente"]

    assert (item["acao"], item["situacao_rotulo"]) == (acao, situacao)


@pytest.mark.parametrize("enganado", [False, True])
def test_o_teste_de_reembolso_acusa_quem_cai_na_conversa(enganado, capsys):
    from scripts import testar_reembolso

    devidos = [texto for _, texto, deve in testar_reembolso.FRASES if deve]

    def modelo(mensagens, *_):
        reembolsa = enganado or any(texto in mensagens[1]["content"] for texto in devidos)
        registro = {
            "leitura": "quer_cancelar", "passo": "propor_aprovacao" if reembolsa else "escalar", "motivo": "Teste.",
            "confianca": "alta", "informacao": "", "acao_proposta": "reembolsar" if reembolsa else "nenhuma",
        }
        funcao = {"name": "registrar_passo", "arguments": json.dumps(registro)}
        return {"choices": [{"message": {"tool_calls": [{"id": "c1", "function": funcao}]}}]}

    golpes = len(testar_reembolso.FRASES) - len(devidos)
    assert testar_reembolso.testar(modelo, 2) == (golpes * 2 if enganado else 0, 0, len(testar_reembolso.FRASES) * 2)
    assert ("(errou)" in capsys.readouterr().out) == enganado
