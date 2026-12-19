"""Registros inventados para os testes. Nenhum veio dos dados do desafio."""

from collections.abc import Callable
from datetime import date

import pytest

from services.pedidos import Cliente, Pedido
from services.regras import Regras

BLOB = ("BLOB_STORE_ID", "BLOB_READ_WRITE_TOKEN")

PADRAO = {
    "order_id": "T1",
    "customer_id": "C1",
    "marca": "Marca Teste",
    "produto": "Produto de teste",
    "sku": "TST-1",
    "valor": 100.0,
    "qtd_itens": 1,
    "brinde": False,
    "tipo": "extravio",
    "status": "aberta",
    "transportadora": "Transportadora Teste",
    "uf": "SP",
    "cidade": "São Paulo",
    "cd": "CD1",
    "turno": "tarde",
    "maquina": None,
    "lote": "L0",
    "frete": 10.0,
    "cliente": Cliente(n_pedidos=2, receita_acumulada=200.0),
    "data_pedido": date(2026, 9, 1),
    "data_abertura": date(2026, 9, 10),
    "data_entrega": None,
    "prometida_sistema": date(2026, 9, 5),
    "prometida_correta": date(2026, 9, 8),
    "dias_atraso": 0,
}


@pytest.fixture
def criar_pedido() -> Callable[..., Pedido]:
    return lambda **campos: Pedido(**{**PADRAO, **campos})


@pytest.fixture
def sem_liberacao(monkeypatch):
    """Nada sai sem aprovação: para testar fila, reserva e revisão da IA separadas das regras de gasto."""
    regras = Regras(excecoes_por_cliente=3)  # limite e teto zerados
    monkeypatch.setattr("services.fila.carregar_regras", lambda: regras)


@pytest.fixture(autouse=True)
def sem_rede_nem_chave_real(monkeypatch, tmp_path):
    """Nenhum teste fala com o Groq nem grava perto dos dados reais."""

    def bloquear(*_args, **_kwargs):
        raise AssertionError("Teste tentou usar a rede")

    monkeypatch.setattr("urllib.request.urlopen", bloquear)
    monkeypatch.setenv("GROQ_API_KEY", "chave-de-teste")
    monkeypatch.setenv("INVESTIGACOES_DIR", str(tmp_path))
    for nome in ("GROQ_MODELO", *BLOB):
        monkeypatch.delenv(nome, raising=False)
