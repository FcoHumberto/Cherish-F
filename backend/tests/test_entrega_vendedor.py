"""Confirmação de entrega pelo vendedor (RN05): o pedido só vira 'Entregue' com os dois lados confirmando."""
import threading

from backend.acesso_dados import banco
from backend.app import criar_app
from backend.negocio import contas, pedidos
from backend.negocio.erros import Conflito, NaoEncontrado, SemPermissao
from backend.tests.base import BaseTeste
from backend.tests.test_web import ClienteWeb


class TestEntregaVendedor(BaseTeste):
    def setUp(self):
        super().setUp()
        self.comprar(1)
        self.item = self.item_do_pedido()["id"]

    def status(self):
        return self.item_do_pedido()["status"]

    def test_vendedor_sozinho_nao_marca_entregue(self):
        pedidos.confirmar_entrega_vendedor(self.vendedor["id"], self.item)
        self.assertEqual(self.status(), "Pendente")

    def test_vendedor_depois_do_comprador(self):
        pedidos.confirmar_recebimento(self.comprador["id"], self.item)
        pedidos.confirmar_entrega_vendedor(self.vendedor["id"], self.item)
        self.assertEqual(self.status(), "Entregue")

    def test_comprador_depois_do_vendedor(self):
        pedidos.confirmar_entrega_vendedor(self.vendedor["id"], self.item)
        pedidos.confirmar_recebimento(self.comprador["id"], self.item)
        self.assertEqual(self.status(), "Entregue")

    def test_so_o_vendedor_dono_do_produto_confirma(self):  # RN09
        outro = contas.cadastrar("Outra Loja", "outra@t.com", "85988880007", "vendedor", "Senha1234")
        with self.assertRaises(SemPermissao):
            pedidos.confirmar_entrega_vendedor(outro["id"], self.item)
        with self.assertRaises(SemPermissao):
            pedidos.confirmar_entrega_vendedor(self.comprador["id"], self.item)

    def test_pedido_inexistente(self):
        with self.assertRaises(NaoEncontrado):
            pedidos.confirmar_entrega_vendedor(self.vendedor["id"], 99999)

    def test_nao_confirma_duas_vezes(self):
        pedidos.confirmar_entrega_vendedor(self.vendedor["id"], self.item)
        with self.assertRaises(Conflito):
            pedidos.confirmar_entrega_vendedor(self.vendedor["id"], self.item)
        pedidos.confirmar_recebimento(self.comprador["id"], self.item)
        with self.assertRaises(Conflito):  # já entregue
            pedidos.confirmar_recebimento(self.comprador["id"], self.item)

    def test_nao_confirma_pedido_perdido(self):
        pedidos.simular_logistica(self.comprador["id"], self.item, "perdido")
        with self.assertRaises(Conflito):
            pedidos.confirmar_entrega_vendedor(self.vendedor["id"], self.item)

    def test_confirmacoes_simultaneas_nao_travam_o_pedido(self):
        """Comprador e vendedor clicam ao mesmo tempo: o pedido precisa terminar 'Entregue'."""
        erros = []

        def agir(funcao, uid):
            try:
                funcao(uid, self.item)
            except Exception as e:  # noqa: BLE001
                erros.append(e)
            finally:
                banco.fechar_conexoes()

        ts = [threading.Thread(target=agir, args=(pedidos.confirmar_recebimento, self.comprador["id"])),
              threading.Thread(target=agir, args=(pedidos.confirmar_entrega_vendedor, self.vendedor["id"]))]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(erros, [])
        self.assertEqual(self.status(), "Entregue")


class TestEntregaVendedorWeb(BaseTeste):
    def setUp(self):
        super().setUp()
        self.app = criar_app()
        self.comprar(1)
        self.item = self.item_do_pedido()["id"]

    def test_botao_aparece_e_funciona_para_o_vendedor(self):
        v = ClienteWeb(self.app)
        v.login("loja@t.com")
        html = v.get(f"/meus-produtos/{self.pid}").get_data(as_text=True)
        self.assertIn("Confirmar entrega", html)
        self.assertIn("Aguardando a confirmação do comprador", html)
        r = v.post(f"/meus-produtos/entrega/{self.item}", {"pid": self.pid})
        self.assertEqual(r.status_code, 302)
        self.assertIn(f"/meus-produtos/{self.pid}", r.headers["Location"])
        html = v.get(f"/meus-produtos/{self.pid}").get_data(as_text=True)
        self.assertNotIn(">Confirmar entrega<", html)
        self.assertIn("Entrega confirmada por você; aguardando o comprador", html)
        self.assertEqual(self.item_do_pedido()["status"], "Pendente")

    def test_fluxo_completo_entre_os_dois_lados(self):
        v, c = ClienteWeb(self.app), ClienteWeb(self.app)
        v.login("loja@t.com")
        c.login("ana@t.com")
        v.post(f"/meus-produtos/entrega/{self.item}", {"pid": self.pid})
        self.assertIn("O vendedor já confirmou a entrega", c.get(f"/pedido/{self.item}").get_data(as_text=True))
        c.post(f"/pedido/{self.item}/recebido")
        self.assertIn("Entregue", c.get("/meus-pedidos").get_data(as_text=True))
        self.assertNotIn("Confirmar entrega", v.get(f"/meus-produtos/{self.pid}").get_data(as_text=True))

    def test_comprador_nao_pode_usar_a_rota_do_vendedor(self):
        c = ClienteWeb(self.app)
        c.login("ana@t.com")
        self.assertEqual(c.post(f"/meus-produtos/entrega/{self.item}").status_code, 403)
        self.assertEqual(self.item_do_pedido()["status"], "Pendente")

    def test_outro_vendedor_recebe_erro(self):
        contas.cadastrar("Outra Loja", "outra@t.com", "85988880007", "vendedor", "Senha1234")
        o = ClienteWeb(self.app)
        o.login("outra@t.com")
        o.post(f"/meus-produtos/entrega/{self.item}")
        with self.app.test_request_context():
            pass
        self.assertEqual(self.item_do_pedido()["status"], "Pendente")
        self.assertEqual(banco.um("SELECT vendedor_confirmou AS v FROM itens_pedido")["v"], 0)
