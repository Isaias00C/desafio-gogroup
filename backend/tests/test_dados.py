from datetime import date
from types import SimpleNamespace

import httpx2
import pytest
from vercel.blob import BlobNotFoundError

from repositories import armazenamento
from repositories.armazenamento import PASTA_BACKEND, pasta_dos_dados
from services.pedidos import DadosIndisponiveis, Rota, carregar, remover_repetidas

PEDIDOS = """order_id,customer_id,marca,data_pedido,valor,sku,descricao_produto,qtd_itens,brinde_no_pedido,tipo_excecao,status,transportadora,uf,cidade,data_prometida,data_entrega,maquina,turno,cd,lote_produto,data_abertura_excecao
T1,C1,Açaí,2026-08-14,50.00,S1,Produto A,2,True,extravio,em_analise,Rápida,SP,São Paulo,2026-08-17,,,manhã,CD1,L1,2026-08-20
T1,C1,Açaí,2026-08-14,50.00,S1,Produto A,2,True,extravio,aberta,Rápida,SP,São Paulo,2026-08-17,,,manhã,CD1,L1,2026-08-20
"""
CLIENTES = """customer_id,n_pedidos,receita_acumulada,data_primeiro_pedido,n_contatos_atendimento
C1,2,90.00,2026-01-01,0
"""
ROTAS = """transportadora,uf_atendida,sla_contratado_dias_uteis,custo_medio_frete
Rápida,SP,2,10.00
"""


def gravar(pasta, pedidos=PEDIDOS):
    (pasta / "pedidos_excecao.csv").write_text(pedidos, encoding="utf-8")
    (pasta / "clientes.csv").write_text(CLIENTES, encoding="utf-8")
    (pasta / "transportadoras.csv").write_text(ROTAS, encoding="utf-8")


def test_repetida_fica_com_o_status_mais_avancado_em_qualquer_ordem():
    a = {"order_id": "T1", "status": "aberta"}
    b = {"order_id": "T1", "status": "aguardando_transportadora"}

    assert remover_repetidas([a, b]) == [b]
    assert remover_repetidas([b, a]) == [b]


def test_carrega_e_junta_os_tres_arquivos(tmp_path):
    gravar(tmp_path)

    [pedido], rotas = carregar(tmp_path)

    assert (pedido.marca, pedido.cidade, pedido.turno) == ("Açaí", "São Paulo", "manhã")
    assert pedido.status == "em_analise"
    assert pedido.linhas_no_arquivo == 2
    assert pedido.brinde is True
    assert pedido.maquina is None
    assert pedido.frete == 10.0
    assert rotas == {("Rápida", "SP"): Rota(2, 10.0)}
    assert pedido.cliente.receita_acumulada == 90.0
    assert pedido.prometida_sistema == date(2026, 8, 17)
    assert pedido.prometida_correta == date(2026, 8, 19)


def test_sem_arquivos_avisa(tmp_path):
    with pytest.raises(DadosIndisponiveis, match="clientes.csv"):
        carregar(tmp_path)


def test_arquivo_fora_do_formato_avisa(tmp_path):
    gravar(tmp_path, PEDIDOS.replace("valor", "preco"))

    with pytest.raises(DadosIndisponiveis, match="fora do formato"):
        carregar(tmp_path)


def test_pasta_vem_do_ambiente(monkeypatch, tmp_path):
    monkeypatch.setenv("DADOS_DIR", str(tmp_path))
    assert pasta_dos_dados() == tmp_path

    monkeypatch.delenv("DADOS_DIR")
    assert pasta_dos_dados().resolve() == PASTA_BACKEND.parent / "dados"


class BlobFalso:
    """Responde como o Vercel Blob, com os arquivos de uma pasta."""

    def __init__(self, pasta):
        self.pasta = pasta

    def get_blob(self, nome, access):
        assert access == "private"
        try:
            return SimpleNamespace(body=(self.pasta / nome).read_bytes())
        except FileNotFoundError:
            raise BlobNotFoundError("não existe") from None


def test_com_blob_conectado_le_do_blob(monkeypatch, tmp_path):
    gravar(tmp_path)
    monkeypatch.setenv("DADOS_DIR", "pasta-que-nao-existe")
    monkeypatch.setenv("BLOB_STORE_ID", "store_teste")
    monkeypatch.setattr(armazenamento, "blob", BlobFalso(tmp_path))

    assert carregar() == carregar(tmp_path)


def test_arquivo_que_falta_no_blob_avisa(monkeypatch, tmp_path):
    monkeypatch.setenv("BLOB_STORE_ID", "store_teste")
    monkeypatch.setattr(armazenamento, "blob", BlobFalso(tmp_path))

    with pytest.raises(DadosIndisponiveis, match="clientes.csv no Vercel Blob"):
        carregar()


def test_blob_fora_do_ar_avisa(monkeypatch):
    def sem_rede(nome, access):
        raise httpx2.ConnectError("sem rede")

    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "token-de-teste")
    monkeypatch.setattr(armazenamento, "blob", SimpleNamespace(get_blob=sem_rede))

    with pytest.raises(DadosIndisponiveis, match="Vercel Blob"):
        carregar()
