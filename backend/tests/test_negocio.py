import time
import unittest

from backend.acesso_dados import banco
from backend.integracoes import stripe_adapter, vault_adapter
from backend.negocio import (acessibilidade, contas, notificacoes, pagamentos, pedidos, produtos, recomendacoes,
                             validacoes)
from backend.negocio.erros import (Conflito, DadosInvalidos, EstoqueInsuficiente, NaoAutenticado, PagamentoRecusado,
                                   SemPermissao)
from backend.tests.base import CARTAO_OK, CPF, ENDERECO, BaseTeste


class TestContas(BaseTeste):
    def test_ct01_login_e_aviso_de_dois_fatores(self):  # CT01 / RF02 / RF04
        r = contas.entrar("ana@t.com", "Senha1234")
        self.assertFalse(r["requer_2fa"])
        self.assertTrue(r["sugerir_2fa"])
        self.assertEqual(contas.autenticar_token(r["token"])["email"], "ana@t.com")

    def test_login_invalido(self):
        with self.assertRaises(NaoAutenticado):
            contas.entrar("ana@t.com", "errada123")

    def test_ct02_email_duplicado(self):  # CT02 / RN01
        with self.assertRaises(Conflito):
            contas.cadastrar("Outra", "ANA@t.com", "85988880009", "comum", "Senha1234")

    def test_telefone_formatado(self):  # RF01.1
        self.assertEqual(self.comprador["telefone"], "+55 (85) 98888-0002")
        self.assertEqual(self.vendedor["telefone"], "+55 (85) 98888-0001")

    def test_campos_obrigatorios(self):
        with self.assertRaises(DadosInvalidos) as c:
            contas.cadastrar("", "x", "123", "x", "1")
        self.assertEqual(set(c.exception.campos), {"nome", "email", "telefone", "tipo", "senha"})

    def test_dois_fatores(self):
        contas.salvar_configuracoes(self.comprador["id"], True, True, True)
        r = contas.entrar("ana@t.com", "Senha1234")
        self.assertTrue(r["requer_2fa"])
        codigo = notificacoes.emails_do_usuario("ana@t.com")[0]["corpo"].split(" é ")[1][:6]
        with self.assertRaises(NaoAutenticado):
            contas.validar_2fa(r["desafio"], "000000" if codigo != "000000" else "111111")
        self.assertIn("token", contas.validar_2fa(r["desafio"], codigo))

    def test_redefinicao_de_senha_por_email(self):  # RF03
        contas.esqueci_senha("ana@t.com", "http://t")
        link = notificacoes.emails_do_usuario("ana@t.com")[0]["corpo"].split("\n")[3]
        token = link.rsplit("/", 1)[1]
        contas.redefinir_senha(token, "NovaSenha99")
        contas.entrar("ana@t.com", "NovaSenha99")
        with self.assertRaises(DadosInvalidos):  # link não pode ser reutilizado
            contas.redefinir_senha(token, "Outra12345")

    def test_edicao_exige_confirmacao(self):  # RF07 / RN03
        with self.assertRaises(DadosInvalidos):
            contas.editar(self.comprador["id"], {"nome": "Novo"}, confirmado=False)
        self.assertEqual(contas.editar(self.comprador["id"], {"nome": "Novo"}, True)["nome"], "Novo")

    def test_excluir_conta(self):  # RF06
        with self.assertRaises(DadosInvalidos):
            contas.excluir(self.comprador["id"], False)
        contas.excluir(self.comprador["id"], True)
        with self.assertRaises(NaoAutenticado):
            contas.entrar("ana@t.com", "Senha1234")

    def test_preferencias_por_usuario(self):  # RF32 / CT11
        contas.salvar_acessibilidade(self.comprador["id"], "grande", 24, "azul_laranja")
        self.assertEqual(contas.obter_preferencias(self.comprador["id"])["produtos_por_vez"], 24)
        self.assertEqual(contas.obter_preferencias(self.vendedor["id"])["produtos_por_vez"], 12)

    def test_hex_avancado(self):  # RF31.3
        p = contas.salvar_acessibilidade(self.comprador["id"], "medio", 12, "avancado", "#aabbcc", "#112233")
        self.assertEqual(p["cores_botoes"]["avancar"], "#AABBCC")
        with self.assertRaises(DadosInvalidos):
            contas.salvar_acessibilidade(self.comprador["id"], "medio", 12, "avancado", "vermelho", "#112233")

    def test_preferencias_e_telefone_cifrados_no_banco(self):  # RNF04
        bruto = banco.um("SELECT telefone_cif FROM usuarios WHERE id=?", (self.comprador["id"],))["telefone_cif"]
        self.assertNotIn("98888", bruto)
        self.assertTrue(bruto.startswith("v1:"))
        self.assertTrue(banco.um("SELECT dados_cif FROM preferencias_usuario WHERE usuario_id=?",
                                 (self.comprador["id"],))["dados_cif"].startswith("v1:"))
        with self.assertRaises(ValueError):
            vault_adapter.decifrar(bruto[:-3] + "AAA")


class TestAcessibilidade(unittest.TestCase):
    def test_presets_pasteis_com_contraste_minimo(self):  # RNF06 / RN07
        for nome, p in acessibilidade.PRESETS.items():
            for cor in (p["avancar"], p["voltar"]):
                texto = acessibilidade.cor_de_texto(cor)
                self.assertGreaterEqual(acessibilidade.contraste(cor, texto), 4.5, nome)
                r, g, b = (int(cor[i:i + 2], 16) for i in (1, 3, 5))
                self.assertGreater((r + g + b) / 3, 150, f"{nome} não é pastel")


class TestProdutos(BaseTeste):
    def test_ct03_vendedor_cadastra_com_comprovante(self):  # CT03 / RF11
        p = produtos.detalhe(self.novo_produto("Vaso", 7, "10,50", 10))
        self.assertEqual((p["estoque"], p["preco_final"]), (7, 945))

    def test_cadastro_exige_comprovante(self):
        with self.assertRaises(DadosInvalidos):
            produtos.cadastrar(self.vendedor, {"nome": "Vaso", "descricao": "Descrição longa", "preco": "5", "estoque": 1}, "", "")

    def test_ct04_usuario_comum_nao_acessa_meus_produtos(self):  # CT04
        with self.assertRaises(SemPermissao):
            produtos.meus_produtos(self.comprador)
        with self.assertRaises(SemPermissao):
            produtos.cadastrar(self.comprador, {}, "registro_producao", "ABCDE")

    def test_so_o_dono_edita(self):
        outro = contas.cadastrar("Outro", "o@t.com", "85988880005", "vendedor", "Senha1234")
        with self.assertRaises(SemPermissao):
            produtos.editar(outro, self.pid, {"nome": "X", "descricao": "x" * 12, "preco": "1", "estoque": 1})

    def test_busca_e_paginacao(self):
        for i in range(5):
            self.novo_produto(f"Item {i}")
        r = produtos.listar("item", "", 1, 2)
        self.assertEqual((r["total"], r["paginas"], len(r["itens"])), (5, 3, 2))


class TestCompra(BaseTeste):
    def test_ct05_estoque_atualizado_apos_compra(self):  # CT05 / RF12
        self.comprar(1)
        self.assertEqual(produtos.detalhe(self.pid)["estoque"], 4)

    def test_ct07_cartao_aprovado_gera_recibo_e_esvazia_carrinho(self):  # CT07
        pag = self.comprar(2)
        self.assertEqual(pag["status"], "aprovado")
        self.assertEqual(pedidos.contar_carrinho(self.comprador["id"]), 0)
        self.assertIn("Recibo do pedido", notificacoes.emails_do_usuario("ana@t.com")[0]["assunto"])

    def test_ct08_vendedor_recebe_notificacao(self):  # CT08 / RF13
        self.comprar(1)
        self.assertEqual(notificacoes.contar_nao_lidas(self.vendedor["id"]), 1)

    def test_cartao_recusado_mantem_itens_no_carrinho(self):
        pedidos.adicionar_ao_carrinho(self.comprador, self.pid, 1)
        with self.assertRaises(PagamentoRecusado):
            pagamentos.iniciar(self.comprador, "cartao", ENDERECO, CPF, {**CARTAO_OK, "numero": "4000 0000 0000 0002"})
        self.assertEqual(pedidos.contar_carrinho(self.comprador["id"]), 1)
        self.assertEqual(produtos.detalhe(self.pid)["estoque"], 5)

    def test_cpf_invalido(self):
        pedidos.adicionar_ao_carrinho(self.comprador, self.pid, 1)
        with self.assertRaises(DadosInvalidos):
            pagamentos.iniciar(self.comprador, "pix", ENDERECO, "111.111.111-11")

    def test_nao_compra_proprio_produto(self):
        with self.assertRaises(Conflito):
            pedidos.adicionar_ao_carrinho(self.vendedor, self.pid, 1)

    def test_nao_ultrapassa_estoque(self):
        with self.assertRaises(EstoqueInsuficiente):
            pedidos.adicionar_ao_carrinho(self.comprador, self.pid, 6)

    def test_estoque_insuficiente_em_compras_simultaneas(self):  # 7.7
        outra = contas.cadastrar("Bia", "bia@t.com", "85988880003", "comum", "Senha1234")
        pedidos.adicionar_ao_carrinho(self.comprador, self.pid, 4)
        pedidos.adicionar_ao_carrinho(outra, self.pid, 4)
        pagamentos.iniciar(self.comprador, "cartao", ENDERECO, CPF, CARTAO_OK)
        with self.assertRaises(EstoqueInsuficiente):
            pagamentos.iniciar(outra, "cartao", ENDERECO, CPF, CARTAO_OK)
        self.assertEqual(produtos.detalhe(self.pid)["estoque"], 1)  # nunca negativo

    def test_ct06_pix_expira_e_devolve_itens(self):  # CT06 / RF21.3
        pedidos.adicionar_ao_carrinho(self.comprador, self.pid, 2)
        pag = pagamentos.iniciar(self.comprador, "pix", ENDERECO, CPF)
        self.assertEqual(pedidos.contar_carrinho(self.comprador["id"]), 0)
        banco.executar("UPDATE pagamentos SET expira_em=? WHERE id=?", (time.time() - 1, pag["id"]))
        self.assertEqual(pagamentos.status(self.comprador["id"], pag["id"])["status"], "expirado")
        self.assertEqual(pedidos.listar_carrinho(self.comprador["id"])["itens"][0]["quantidade"], 2)
        self.assertEqual(produtos.detalhe(self.pid)["estoque"], 5)

    def test_pix_dura_10_minutos(self):
        pedidos.adicionar_ao_carrinho(self.comprador, self.pid, 1)
        pag = pagamentos.iniciar(self.comprador, "pix", ENDERECO, CPF)
        self.assertAlmostEqual(pagamentos.status(self.comprador["id"], pag["id"])["restante_segundos"], 600, delta=3)

    def test_webhook_idempotente(self):  # 7.7: notificação duplicada
        pedidos.adicionar_ao_carrinho(self.comprador, self.pid, 1)
        pag = pagamentos.iniciar(self.comprador, "pix", ENDERECO, CPF)
        corpo, ass = stripe_adapter.montar_evento("payment.succeeded", pag["referencia_stripe"])
        self.assertEqual(pagamentos.processar_webhook(corpo, ass)["resultado"], "aprovado")
        self.assertEqual(pagamentos.processar_webhook(corpo, ass)["resultado"], "duplicado")
        corpo2, ass2 = stripe_adapter.montar_evento("payment.succeeded", pag["referencia_stripe"])  # outro id de evento
        self.assertEqual(pagamentos.processar_webhook(corpo2, ass2)["resultado"], "ignorado")
        self.assertEqual(produtos.detalhe(self.pid)["estoque"], 4)
        self.assertEqual(len(pedidos.listar_pedidos(self.comprador["id"])), 1)

    def test_webhook_com_assinatura_falsa(self):
        corpo, _ = stripe_adapter.montar_evento("payment.succeeded", "pay_x")
        with self.assertRaises(NaoAutenticado):
            pagamentos.processar_webhook(corpo, "t=1,v1=abc")

    def test_ct12_sem_dados_sensiveis_no_banco(self):  # CT12 / RNF03 / RN06
        self.comprar(1)
        pedidos.adicionar_ao_carrinho(self.comprador, self.pid, 1)
        pagamentos.iniciar(self.comprador, "pix", ENDERECO, CPF)
        tabelas = [r["name"] for r in banco.todos("SELECT name FROM sqlite_master WHERE type='table'")]
        for t in tabelas:
            for linha in banco.todos(f"SELECT * FROM {t}"):
                texto = str(linha)
                for proibido in ("529.982.247-25", "52998224725", "4242424242424242", "4242 4242 4242 4242"):
                    self.assertNotIn(proibido, texto, f"{proibido} encontrado em {t}")
        import pathlib
        from backend import config
        for arq in pathlib.Path(config.DADOS_DIR).glob("*.jsonl"):
            self.assertNotIn("4242", arq.read_text())

    def test_ct09_reembolso_unico(self):  # CT09 / RF25 / RN02
        self.comprar(1)
        i = self.item_do_pedido()
        with self.assertRaises(Conflito):  # só com status Perdido
            pedidos.solicitar_reembolso(self.comprador["id"], i["id"])
        pedidos.simular_logistica(self.comprador["id"], i["id"], "perdido")
        pedidos.solicitar_reembolso(self.comprador["id"], i["id"])
        self.assertEqual(self.item_do_pedido()["status"], "Reembolso solicitado")
        with self.assertRaises(Conflito):
            pedidos.solicitar_reembolso(self.comprador["id"], i["id"])

    def test_pedido_de_outro_usuario_inacessivel(self):  # RN09
        self.comprar(1)
        with self.assertRaises(SemPermissao):
            pedidos.detalhes(self.vendedor["id"], self.item_do_pedido()["id"])

    def test_entregue_exige_duas_confirmacoes(self):  # RN05
        self.comprar(1)
        i = self.item_do_pedido()
        pedidos.confirmar_recebimento(self.comprador["id"], i["id"])
        self.assertEqual(self.item_do_pedido()["status"], "Pendente")
        pedidos.simular_logistica(self.comprador["id"], i["id"], "entregador_confirma")
        self.assertEqual(self.item_do_pedido()["status"], "Entregue")

    def test_avaliacao_so_apos_entrega_e_respeita_privacidade(self):  # RF29
        self.comprar(1)
        i = self.item_do_pedido()
        with self.assertRaises(SemPermissao):
            produtos.avaliar(self.comprador, self.pid, 5, "ótimo")
        pedidos.confirmar_recebimento(self.comprador["id"], i["id"])
        pedidos.simular_logistica(self.comprador["id"], i["id"], "entregador_confirma")
        contas.salvar_configuracoes(self.comprador["id"], False, False, True)
        produtos.avaliar(self.comprador, self.pid, 5, "ótimo")
        self.assertEqual(produtos.detalhe(self.pid)["avaliacoes"][0]["autor_exibido"], "Usuário anônimo")
        with self.assertRaises(Conflito):
            produtos.avaliar(self.comprador, self.pid, 4, "de novo")

    def test_ct10_recomendacoes_seguem_a_preferencia(self):  # CT10 / RF16
        outro = self.novo_produto("Prato", categoria="Casa")
        self.comprar(1)
        recs = recomendacoes.recomendar(self.comprador["id"])
        self.assertIn(outro, [p["id"] for p in recs])
        contas.salvar_configuracoes(self.comprador["id"], True, False, False)
        self.assertIsNone(recomendacoes.recomendar(self.comprador["id"]))

    def test_acessados_recentemente(self):  # RF26
        recomendacoes.registrar_acesso(self.comprador["id"], self.pid)
        self.assertEqual(recomendacoes.acessados_recentes(self.comprador["id"])[0]["id"], self.pid)

    def test_carrinho_individual(self):  # RF34
        pedidos.adicionar_ao_carrinho(self.comprador, self.pid, 1)
        self.assertEqual(pedidos.contar_carrinho(self.vendedor["id"]), 0)


class TestValidacoes(unittest.TestCase):
    def test_cpf(self):
        self.assertTrue(validacoes.cpf_valido(CPF))
        self.assertFalse(validacoes.cpf_valido("123.456.789-00"))

    def test_preco(self):
        self.assertEqual(produtos.centavos("1.234,50"), 123450)
        self.assertIsNone(produtos.centavos("abc"))


if __name__ == "__main__":
    unittest.main()
