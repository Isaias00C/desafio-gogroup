"""A IA executa o que a regra libera. Registros, respostas do modelo e endereços são inventados."""

import json
import smtplib

import pytest

from agente import executor
from agente.laco import RespostaInvalida
from agente.validacao import validar_email
from repositories import correio
from repositories.execucoes_json import ARQUIVO
from scripts.executar_agente import executar_lote
from services.execucoes import Execucoes, candidatos, tarefa_de
from services.fila import montar_fila
from services.regras import Regras
from services.simulacao import paginar_casos
REGRAS = Regras(limite_por_acao=60.0, teto_por_dia=5000.0, excecoes_por_cliente=3)


@pytest.fixture
def fila(criar_pedido):
    pedidos = [
        criar_pedido(order_id="MSG1", customer_id="CLI-A", tipo="endereco_divergente", valor=300.0),
        criar_pedido(order_id="MSG2", customer_id="CLI-B", tipo="rastreio_parado", dias_atraso=3, valor=200.0),
        criar_pedido(order_id="REENVIO", customer_id="CLI-C", tipo="extravio", valor=80.0),
        criar_pedido(order_id="CARO", customer_id="CLI-D", tipo="extravio", valor=900.0),
    ]
    montada = tuple(montar_fila(pedidos, regras=REGRAS))
    return montada


def resposta(nome: str, **argumentos) -> dict:
    chamada = {"id": "c1", "type": "function", "function": {"name": nome, "arguments": json.dumps(argumentos)}}
    return {"choices": [{"message": {"tool_calls": [chamada]}}]}


def modelo(*respostas):
    """Devolve as respostas na ordem e guarda o que foi pedido."""
    pedidos = []

    def conversar(mensagens, ferramentas, escolha, tempo_limite):
        pedidos.append((list(mensagens), [f["function"]["name"] for f in ferramentas], escolha))
        return respostas[len(pedidos) - 1]

    conversar.pedidos = pedidos
    return conversar


def email_para(excecao, texto_extra: str = "") -> dict:
    tarefa = tarefa_de(excecao)
    pedido = excecao.pedido.order_id
    texto = {
        "confirmar_endereco": f"Olá. O endereço do pedido {pedido} não confere. Envie o endereço completo.",
        "cobrar_transportadora": f"Informem a localização atual do pedido {pedido}.",
        "reenviar": f"Enviar de novo o produto do pedido {pedido} e confirmar quando sair.",
    }[tarefa.acao]
    if tarefa.destinatario == "cliente":
        texto += f"\n\nEquipe {excecao.pedido.marca}"
    return resposta(
        "enviar_email", destinatario=tarefa.destinatario, assunto=f"Pedido {pedido}", texto=texto + texto_extra
    )


def por_id(fila):
    return {e.pedido.order_id: e for e in fila}


def test_so_entra_o_que_a_regra_libera_para_hoje_do_maior_valor_para_o_menor(fila):
    escolhidos = candidatos(fila)

    assert {e.pedido.order_id for e in escolhidos} == {"MSG1", "MSG2", "REENVIO"}  # CARO pede aprovação
    assert [e.ordem_valor for e in escolhidos] == sorted(e.ordem_valor for e in escolhidos)
    assert {tarefa_de(e).destinatario for e in escolhidos} == {"cliente", "transportadora", "cd"}


def test_o_que_ficou_para_outro_dia_do_teto_nao_e_executado(criar_pedido):
    pedidos = [criar_pedido(order_id=f"R{n}", customer_id=f"C{n}", tipo="extravio", valor=80.0) for n in range(3)]
    um_por_dia = Regras(limite_por_acao=60.0, teto_por_dia=40.0, excecoes_por_cliente=3)
    fila = montar_fila(pedidos, regras=um_por_dia)

    assert sorted(e.dia_liberacao for e in fila if e.liberado) == [1, 2, 3]
    assert [e.dia_liberacao for e in candidatos(fila)] == [1]


def test_os_fatos_nao_levam_cliente_valor_nem_cidade(fila):
    for excecao in candidatos(fila):
        texto = executor.fatos(tarefa_de(excecao))
        for proibido in (excecao.pedido.customer_id, "R$", excecao.pedido.cidade):
            assert proibido not in texto


def test_executa_com_uma_chamada_grava_na_caixa_de_saida_e_nao_repete(fila, tmp_path):
    excecao = por_id(fila)["REENVIO"]
    conversar = modelo(email_para(excecao))
    feitas = Execucoes()

    guardada = feitas.executar(excecao, conversar)

    assert (guardada["resultado"], guardada["envio"], guardada["destinatario"]) == ("enviado", "simulado", "cd")
    [(mensagens, ferramentas, escolha)] = conversar.pedidos
    assert (ferramentas, escolha) == (["enviar_email", "passar_para_pessoa"], "required")
    assert "REENVIO" in mensagens[1]["content"]
    gravado = json.loads((tmp_path / ARQUIVO).read_text(encoding="utf-8"))
    assert gravado["execucoes"]["REENVIO"]["texto"] == guardada["texto"]
    assert {e.pedido.order_id for e in Execucoes().pendentes(fila)} == {"MSG1", "MSG2"}


def test_email_recusado_ganha_uma_segunda_chance(fila):
    excecao = por_id(fila)["MSG1"]
    conversar = modelo(email_para(excecao, "\nVamos fazer o reembolso."), email_para(excecao))

    guardada = Execucoes().executar(excecao, conversar)

    assert guardada["resultado"] == "enviado" and "reembolso" not in guardada["texto"]
    assert "Recusado" in conversar.pedidos[1][0][-1]["content"]
    assert conversar.pedidos[1][0][-1]["tool_call_id"] == "c1"


def test_recusado_duas_vezes_vai_para_uma_pessoa_sem_envio(fila):
    excecao = por_id(fila)["MSG1"]
    ruim = email_para(excecao, "\nVamos fazer o reembolso.")

    guardada = Execucoes().executar(excecao, modelo(ruim, ruim))

    assert (guardada["resultado"], guardada["envio"], guardada["texto"]) == ("passou_para_pessoa", None, None)
    assert guardada["motivo"] == executor.NAO_PASSOU


def test_a_ia_pode_passar_para_uma_pessoa(fila):
    excecao = por_id(fila)["MSG2"]

    guardada = Execucoes().executar(excecao, modelo(resposta("passar_para_pessoa", motivo="Falta confirmar.")))

    assert (guardada["resultado"], guardada["motivo"]) == ("passou_para_pessoa", "Falta confirmar.")
    assert (guardada["envio"], guardada["destinatario"], guardada["assunto"]) == (None, None, None)


def test_sem_chamada_de_ferramenta_nada_e_gravado(fila, tmp_path):
    vazia = {"choices": [{"message": {"content": "ok"}}]}

    with pytest.raises(RespostaInvalida):
        Execucoes().executar(por_id(fila)["MSG1"], modelo(vazia, vazia))

    assert not (tmp_path / ARQUIVO).exists()


@pytest.mark.parametrize(
    ("campos", "motivo"),
    [
        ({"destinatario": "cliente"}, "precisa ir para cd"),
        ({"assunto": "Envio", "texto": "Reenviar o produto e confirmar."}, "número do pedido"),
        ({"texto": "Pedido REENVIO: reenviar. Custo de R$ 30,00."}, "não está nos dados"),
        ({"texto": "Pedido REENVIO: reenviar em 01/12/2026."}, "a data"),
        ({"texto": "O pedido REENVIO foi entregue, reenviar."}, "contradiz"),
        ({"texto": "Pedido REENVIO sem atualização desde 10/09/2026."}, "desde quando"),
    ],
)
def test_o_email_e_conferido_contra_os_fatos(fila, campos, motivo):
    tarefa = tarefa_de(por_id(fila)["REENVIO"])
    email = {"destinatario": "cd", "assunto": "Pedido REENVIO", "texto": "Reenviar o pedido REENVIO.", **campos}

    erros = validar_email(email, tarefa.acao, tarefa.destinatario, tarefa.pedido, executor.fatos(tarefa))

    assert any(motivo in erro for erro in erros), erros


def test_mudou_o_pedido_o_que_foi_feito_deixa_de_valer(fila, criar_pedido):
    feitas = Execucoes()
    feitas.executar(por_id(fila)["REENVIO"], modelo(email_para(por_id(fila)["REENVIO"])))
    outro = criar_pedido(order_id="REENVIO", customer_id="CLI-C", tipo="extravio", valor=80.0,
                         status="aguardando_cliente")

    assert set(feitas.vigentes(fila)) == {"REENVIO"}
    assert feitas.vigentes(montar_fila([outro], regras=REGRAS)) == {}


def test_casos_com_execucao_vem_primeiro_sem_perder_a_ordem():
    acompanhamento = {"atendidos_pelo_agente": [{"order_id": o} for o in ("A", "B", "C", "D")]}
    execucoes = {"C": {"resultado": "enviado"}, "D": {"resultado": "passou_para_pessoa"}}

    primeira = paginar_casos(acompanhamento, execucoes=execucoes, por_pagina=3)

    assert [i["order_id"] for i in primeira["itens"]] == ["C", "D", "A"]
    assert (primeira["total"], primeira["executados_pela_ia"]) == (4, 1)


def test_o_lote_pula_o_que_ja_foi_feito_e_respeita_o_maximo(fila):
    feitas = Execucoes()
    primeiro, segundo = candidatos(fila)[:2]

    assert executar_lote(fila, feitas, modelo(email_para(primeiro)), 1) == {"enviado": 1, "passou_para_pessoa": 0}
    assert executar_lote(fila, feitas, modelo(email_para(segundo)), 1) == {"enviado": 1, "passou_para_pessoa": 0}
    assert len(feitas.pendentes(fila)) == 1


def test_sem_smtp_o_envio_e_simulado(monkeypatch):
    monkeypatch.setenv("EMAIL_TESTE", "teste@exemplo.com")  # sem SMTP_SERVIDOR

    assert correio.enviar("cliente", "Assunto", "Texto") == "simulado"


class SmtpDeMentira:
    enviados: list = []

    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def starttls(self, context):
        assert context is not None

    def send_message(self, mensagem, to_addrs):
        self.enviados.append((mensagem, to_addrs))


@pytest.fixture
def smtp(monkeypatch):
    monkeypatch.setattr(smtplib, "SMTP", SmtpDeMentira)
    monkeypatch.setattr(SmtpDeMentira, "enviados", [])
    monkeypatch.setenv("SMTP_SERVIDOR", "smtp.exemplo.com")
    monkeypatch.delenv("SMTP_PORTA", raising=False)
    monkeypatch.delenv("SMTP_REMETENTE", raising=False)
    return SmtpDeMentira


def test_o_teste_de_envio_so_vai_para_o_email_de_teste(smtp, monkeypatch):
    monkeypatch.setenv("EMAIL_TESTE", "teste@exemplo.com")

    assert correio.enviar("cliente", "Pedido\nX", "Escreva para outro@exemplo.com") == "teste"

    [(mensagem, para)] = smtp.enviados
    assert para == ["teste@exemplo.com"] and mensagem["To"] == "teste@exemplo.com"
    assert mensagem["Cc"] is None and mensagem["Bcc"] is None
    assert mensagem["Subject"] == "[TESTE, seria para cliente] Pedido X"


def test_email_de_teste_com_dois_enderecos_nao_envia(smtp, monkeypatch):
    monkeypatch.setenv("EMAIL_TESTE", "a@exemplo.com, b@exemplo.com")

    with pytest.raises(correio.FalhaNoEnvio):
        correio.enviar("cliente", "Assunto", "Texto")
    assert smtp.enviados == []


# O que o agente não atende volta para o time


def passar(fila, order_id: str, motivo: str = "Falta confirmar.") -> None:
    Execucoes().executar(por_id(fila)[order_id], modelo(resposta("passar_para_pessoa", motivo=motivo)))


def buscar(caminho: str) -> dict:
    return client.get(caminho).json()
