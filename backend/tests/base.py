import os
import shutil
import tempfile
import unittest

os.environ["CHERISH_EVENTOS_SINCRONOS"] = "1"
os.environ["CHERISH_AGENDADOR"] = "0"

from backend import config  # noqa: E402
from backend.acesso_dados import banco  # noqa: E402
from backend.negocio import contas, inicializacao, pedidos, produtos  # noqa: E402

CPF = "529.982.247-25"
ENDERECO = "Rua Silva Jatahy, Meireles, Fortaleza - CE"
CARTAO_OK = {"numero": "4242 4242 4242 4242", "validade": "12/35", "cvv": "123", "nome": "MARIA TESTE"}


class BaseTeste(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        config.definir_dados_dir(self.dir)
        config.definir_database_url(os.environ.get("TEST_DATABASE_URL", ""))  # vazio = SQLite temporário
        inicializacao.preparar()
        banco.limpar_dados()
        self.vendedor = contas.cadastrar("Loja Teste", "loja@t.com", "85988880001", "vendedor", "Senha1234")
        self.comprador = contas.cadastrar("Ana", "ana@t.com", "+55 (85) 98888-0002", "comum", "Senha1234")
        self.pid = self.novo_produto("Caneca", estoque=5)

    def tearDown(self):
        banco.fechar_conexoes()
        config.definir_database_url("")
        shutil.rmtree(self.dir, ignore_errors=True)

    def novo_produto(self, nome, estoque=5, preco="40,00", promocao=0, categoria="Casa"):
        return produtos.cadastrar(self.vendedor, {"nome": nome, "descricao": "Descrição longa do produto.", "preco": preco,
                                                  "estoque": estoque, "promocao": promocao, "categoria": categoria},
                                  "nota_fiscal_fabricante", "NF-0001")

    def comprar(self, qtd=1, pid=None, forma="cartao"):
        from backend.negocio import pagamentos
        pedidos.adicionar_ao_carrinho(self.comprador, pid or self.pid, qtd)
        return pagamentos.iniciar(self.comprador, forma, ENDERECO, CPF, CARTAO_OK if forma == "cartao" else None)

    def item_do_pedido(self):
        return pedidos.listar_pedidos(self.comprador["id"])[0]
