"""Fluxos ponta a ponta pelas páginas e pela API REST."""
import re
import time
import unittest

from backend.acesso_dados import banco
from backend.app import criar_app
from backend.tests.base import CPF, BaseTeste


class ClienteWeb:
    def __init__(self, app):
        self.c = app.test_client()

    def token(self):
        with self.c.session_transaction() as s:
            s.setdefault("csrf", "tok-teste")
            return s["csrf"]

    def get(self, url, **kw):
        return self.c.get(url, **kw)

    def post(self, url, data=None, **kw):
        d = dict(data or {})
        d["csrf_token"] = self.token()
        return self.c.post(url, data=d, **kw)

    def login(self, email):
        return self.post("/login", {"email": email, "senha": "Senha1234"})


class TestWeb(BaseTeste):
    def setUp(self):
        super().setUp()
        self.app = criar_app()
        self.web = ClienteWeb(self.app)

    def test_pagina_inicial_e_publica_com_logo_e_tema(self):  # RF35 / RF36 / RF37
        r = self.web.get("/")
        html = r.get_data(as_text=True)
        self.assertEqual(r.status_code, 200)
        self.assertIn("img/logo.png", html)
        self.assertIn('id="tema-botao"', html)
        self.assertIn("Caneca", html)
        self.assertNotIn("Carrinho de Compras <span", html)  # sem login não há botão do carrinho

    def test_rf38_redireciona_para_login(self):
        for url in ("/meus-pedidos", "/acessados", "/perfil"):
            r = self.web.get(url)
            self.assertEqual(r.status_code, 302)
            self.assertIn("/login", r.headers["Location"])

    def test_formulario_sem_csrf_e_rejeitado(self):
        r = self.web.c.post("/login", data={"email": "ana@t.com", "senha": "Senha1234"})
        self.assertEqual(r.status_code, 400)

    def test_jornada_de_compra_com_pix(self):
        w = self.web
        w.login("ana@t.com")
        w.post(f"/produto/{self.pid}/carrinho", {"quantidade": 2})
        self.assertIn("Carrinho de Compras <span", w.get("/").get_data(as_text=True))  # RF18
        self.assertIn("Continuar para a compra", w.get("/carrinho").get_data(as_text=True))
        w.post("/compra/entrega", {"endereco": "Rua Silva Jatahy, Meireles, Fortaleza - CE"})
        self.assertIn("Prosseguir para forma de pagamento", w.get("/compra/recibo").get_data(as_text=True))
        r = w.post("/compra/pagamento", {"forma": "pix", "cpf": CPF})
        self.assertEqual(r.status_code, 302)
        pix = r.headers["Location"]
        html = w.get(pix).get_data(as_text=True)
        self.assertIn("PIX copia e cola", html)
        self.assertIn("<svg", html)
        pid = int(re.search(r"/pix/(\d+)", pix).group(1))
        w.post(f"{pix}/simular")
        self.assertEqual(w.get(f"/api/v1/pagamentos/{pid}/status").get_json()["status"], "aprovado")
        self.assertIn("Pagamento bem-sucedido!", w.get(f"/compra/concluido/{pid}").get_data(as_text=True))
        pedidos = w.get("/meus-pedidos").get_data(as_text=True)
        self.assertIn("Pendente", pedidos)
        self.assertIn("Detalhes", pedidos)

    def test_pix_expirado_volta_ao_carrinho(self):
        w = self.web
        w.login("ana@t.com")
        w.post(f"/produto/{self.pid}/carrinho", {"quantidade": 1})
        w.post("/compra/entrega", {"endereco": "Rua Silva Jatahy, Meireles, Fortaleza - CE"})
        pix = w.post("/compra/pagamento", {"forma": "pix", "cpf": CPF}).headers["Location"]
        banco.executar("UPDATE pagamentos SET expira_em=?", (time.time() - 5,))
        r = w.get(pix)
        self.assertEqual(r.status_code, 302)
        self.assertIn("/carrinho", r.headers["Location"])

    def test_vendedor_ve_meus_produtos_e_comprador_nao(self):  # RF08 / RF09
        w = self.web
        w.login("ana@t.com")
        self.assertEqual(w.get("/meus-produtos").status_code, 403)
        w2 = ClienteWeb(self.app)
        w2.login("loja@t.com")
        html = w2.get("/meus-produtos").get_data(as_text=True)
        self.assertIn("Adicionar Produto", html)
        self.assertEqual(w2.get(f"/meus-produtos/{self.pid}").status_code, 200)

    def test_alteracao_de_perfil_exige_confirmacao(self):  # RF07
        w = self.web
        w.login("ana@t.com")
        dados = {"nome": "Ana Maria", "email": "ana@t.com", "telefone": "+55 (85) 98888-0002", "tipo": "comum"}
        w.post("/perfil", dados)
        self.assertIn("Ana", w.get("/perfil").get_data(as_text=True))
        self.assertNotIn("Ana Maria", w.get("/perfil").get_data(as_text=True))
        w.post("/perfil", {**dados, "confirmar": "1"})
        self.assertIn("Ana Maria", w.get("/perfil").get_data(as_text=True))

    def test_cores_do_usuario_aplicadas_no_css(self):  # RF31
        w = self.web
        w.login("ana@t.com")
        w.post("/configuracoes/acessibilidade", {"tamanho_fonte": "grande", "produtos_por_vez": "6", "preset": "avancado",
                                                 "avancar_hex": "#A1B2C3", "voltar_hex": "#C3B2A1"})
        html = w.get("/").get_data(as_text=True)
        self.assertIn("--btn-avancar:#A1B2C3", html)
        self.assertIn("--fs:18px", html)
        w2 = ClienteWeb(self.app)  # outro usuário não é afetado (RF32)
        self.assertNotIn("#A1B2C3", w2.get("/").get_data(as_text=True))

    def test_api(self):
        c = self.app.test_client()
        r = c.post("/api/v1/auth/login", json={"email": "ana@t.com", "senha": "Senha1234"})
        h = {"Authorization": "Bearer " + r.get_json()["token"]}
        self.assertEqual(c.get(f"/api/v1/produtos/{self.pid}").get_json()["estoque"], 5)
        self.assertEqual(c.get("/api/v1/produtos/abc").status_code, 400)
        self.assertEqual(c.get("/api/v1/produtos/999").status_code, 404)
        self.assertEqual(c.post("/api/v1/carrinho/itens", json={"produto_id": self.pid}).status_code, 401)
        self.assertEqual(c.post("/api/v1/carrinho/itens", json={"produto_id": self.pid, "quantidade": 1}, headers=h).status_code, 201)
        self.assertEqual(c.post("/api/v1/carrinho/itens", json={"produto_id": self.pid, "quantidade": 9}, headers=h).status_code, 409)
        self.assertEqual(c.post("/api/v1/usuarios", json={"nome": "x"}).status_code, 422)
        self.assertEqual(c.post("/api/v1/usuarios", json={"nome": "Ana2", "email": "ana@t.com", "telefone": "85988880011",
                                                          "tipo": "comum", "senha": "Senha1234"}).status_code, 409)
        self.assertEqual(c.post("/api/v1/pagamentos/webhook", data=b"{}", headers={"Stripe-Signature": "x"}).status_code, 401)
        r = c.post("/api/v1/pedidos", json={"forma": "pix", "endereco": "Rua Silva Jatahy, Meireles, Fortaleza - CE", "cpf": CPF}, headers=h)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(c.post("/api/v1/pedidos/1/reembolso", headers=h).status_code, 404)

    def test_ct11_demo_logistica_e_reembolso_na_web(self):
        w = self.web
        w.login("ana@t.com")
        self.comprador_id = self.comprador["id"]
        w.post(f"/produto/{self.pid}/carrinho", {"quantidade": 1})
        w.post("/compra/entrega", {"endereco": "Rua Silva Jatahy, Meireles, Fortaleza - CE"})
        w.post("/compra/pagamento", {"forma": "cartao", "cpf": CPF, "cartao_numero": "4242424242424242",
                                     "nome_cartao": "ANA", "validade": "12/35", "cvv": "123"})
        item = banco.um("SELECT id FROM itens_pedido")["id"]
        w.post(f"/demo/logistica/{item}/perdido")
        self.assertIn("Reembolso", w.get(f"/pedido/{item}").get_data(as_text=True))
        w.post(f"/pedido/{item}/reembolso")
        html = w.get(f"/pedido/{item}").get_data(as_text=True)
        self.assertIn("Reembolso solicitado", html)
        self.assertIn("disabled", html)


if __name__ == "__main__":
    unittest.main()
