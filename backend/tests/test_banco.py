"""Garantias da camada de dados: portabilidade SQLite/PostgreSQL, persistência no banco e segredos."""
import os
import pathlib
import re
import unittest
from unittest import mock

from backend import config
from backend.acesso_dados import banco
from backend.integracoes import vault_adapter
from backend.tests.base import BaseTeste

RAIZ = pathlib.Path(__file__).resolve().parent.parent


class TestPortabilidade(unittest.TestCase):
    def test_placeholders_traduzidos_para_postgres(self):
        c = banco.Conexao(None, True, None)
        self.assertEqual(c._traduzir("SELECT * FROM t WHERE a=? AND b IN (?,?)"), "SELECT * FROM t WHERE a=%s AND b IN (%s,%s)")
        self.assertEqual(banco.Conexao(None, False, None)._traduzir("a=?"), "a=?")

    def test_migracoes_renderizam_sem_tokens_sobrando(self):
        for pg in (True, False):
            for arq in sorted((RAIZ / "migrations").glob("*.sql")):
                sql = banco._renderizar(arq.read_text(encoding="utf-8"), pg)
                self.assertNotRegex(sql, r"\{[A-Z]+\}", f"{arq.name} pg={pg}")
                if pg:
                    for proibido in ("AUTOINCREMENT", "datetime(", "COLLATE NOCASE"):
                        self.assertNotIn(proibido, sql, arq.name)
                    self.assertIn("SERIAL PRIMARY KEY", sql) if arq.name.startswith("001") else None

    def test_sem_construcoes_exclusivas_do_sqlite_no_codigo(self):
        proibidos = ["lastrowid", "sqlite_master", "INSERT OR ", "AUTOINCREMENT", "datetime('now", "IFNULL(", "randomblob",
                     "GROUP_CONCAT", "executescript"]
        for pasta in ("acesso_dados", "negocio", "integracoes"):
            for arq in (RAIZ / pasta).glob("*.py"):
                if arq.name == "banco.py":
                    continue
                texto = arq.read_text(encoding="utf-8")
                for p in proibidos:
                    self.assertNotIn(p, texto, f"{pasta}/{arq.name} usa {p}")

    def test_sql_nao_tem_percent_literal_que_conflite_com_psycopg(self):
        for arq in (RAIZ / "acesso_dados").glob("repositorio_*.py"):
            for trecho in re.findall(r'"([^"\n]*(?:SELECT|UPDATE|INSERT|DELETE)[^"\n]*)"', arq.read_text(encoding="utf-8")):
                self.assertNotIn("%", trecho, f"{arq.name}: {trecho}")


class TestPersistenciaNoBanco(BaseTeste):
    def test_credenciais_ficam_no_banco(self):
        self.assertEqual(banco.um("SELECT COUNT(*) AS n FROM credenciais_auth0")["n"], 2)
        self.assertNotIn("Senha1234", str(banco.todos("SELECT * FROM credenciais_auth0")))

    def test_email_unico_sem_diferenciar_maiusculas(self):
        with self.assertRaises(banco.IntegridadeViolada):
            banco.executar("INSERT INTO usuarios (nome,email,telefone_cif,tipo) VALUES ('x','ANA@T.COM','','comum')")

    def test_imagens_ficam_no_banco_e_sao_servidas(self):
        from backend.acesso_dados import armazenamento_arquivos as arq
        png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
        nome = arq.salvar_imagem(png)
        self.assertTrue(nome.endswith(".png"))
        self.assertEqual(arq.obter(nome), ("image/png", png))
        self.assertIsNone(arq.salvar_imagem(b"isto nao e imagem"))
        self.assertIsNone(arq.obter("../../etc/passwd"))
        from backend.app import criar_app
        r = criar_app().test_client().get(f"/midia/{nome}")
        self.assertEqual((r.status_code, r.mimetype, r.data), (200, "image/png", png))
        self.assertEqual(criar_app().test_client().get("/midia/inexistente.png").status_code, 404)

    def test_emails_ficam_no_banco(self):
        from backend.integracoes import postmark_adapter as pm
        pm.enviar("Teste@X.com", "Assunto", "Corpo")
        self.assertEqual(pm.listar("teste@x.com")[0]["assunto"], "Assunto")

    def test_timestamps_chegam_como_texto(self):
        self.assertRegex(banco.um("SELECT criado_em FROM usuarios LIMIT 1")["criado_em"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")


class TestSegredos(unittest.TestCase):
    def test_postgres_exige_chave_mestra_fixa(self):
        antes = config.DATABASE_URL
        try:
            config.definir_database_url("postgresql://u:p@localhost/x")
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("CHERISH_VAULT_MESTRE", None)
                with self.assertRaises(RuntimeError):
                    vault_adapter.obter_segredo("flask")
        finally:
            config.definir_database_url(antes)

    def test_segredos_e_chave_vem_do_ambiente(self):
        env = {"CHERISH_VAULT_MESTRE": "abc", "CHERISH_SEGREDO_FLASK": "f", "CHERISH_SEGREDO_JWT": "j",
               "CHERISH_STRIPE_API": "s", "CHERISH_STRIPE_WEBHOOK": "w", "CHERISH_POSTMARK_TOKEN": "p"}
        with mock.patch.dict(os.environ, env):
            self.assertEqual(vault_adapter.obter_segredo("auth0_jwt"), "j")
            self.assertEqual(vault_adapter.decifrar(vault_adapter.cifrar("olá")), "olá")
        with mock.patch.dict(os.environ, {**env, "CHERISH_VAULT_MESTRE": "outra"}):
            with self.assertRaises(ValueError):  # outra chave mestra não decifra
                with mock.patch.dict(os.environ, env):
                    token = vault_adapter.cifrar("segredo")
                vault_adapter.decifrar(token)


if __name__ == "__main__":
    unittest.main()
