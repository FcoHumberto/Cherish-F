"""Verifica as convenções de módulos (5.5): camadas só falam com a vizinha, sem ciclos no negócio."""
import ast
import pathlib
import unittest

RAIZ = pathlib.Path(__file__).resolve().parent.parent


def importados(arquivo):
    arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
    nomes = set()
    for n in ast.walk(arvore):
        if isinstance(n, ast.Import):
            nomes.update(a.name for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module:
            nomes.add(n.module)
            nomes.update(f"{n.module}.{a.name}" for a in n.names)
    return nomes


class TestCamadas(unittest.TestCase):
    def test_apresentacao_nao_acessa_banco_nem_integracoes(self):
        for arq in (RAIZ / "apresentacao").glob("*.py"):
            for nome in importados(arq):
                self.assertFalse(nome.startswith(("backend.acesso_dados", "backend.integracoes", "sqlite3")), f"{arq.name} importa {nome}")

    def test_acesso_a_dados_nao_depende_do_negocio(self):
        for arq in (RAIZ / "acesso_dados").glob("*.py"):
            for nome in importados(arq):
                self.assertFalse(nome.startswith(("backend.negocio", "backend.apresentacao")), f"{arq.name} importa {nome}")

    def test_sem_importacao_circular_entre_modulos_de_negocio(self):
        grafo = {}
        for arq in (RAIZ / "negocio").glob("*.py"):
            grafo[arq.stem] = {n.split(".")[2] for n in importados(arq) if n.startswith("backend.negocio.") and n.count(".") >= 2}
        visitando, feitos = set(), set()

        def dfs(no, caminho):
            self.assertNotIn(no, visitando, f"ciclo: {caminho + [no]}")
            if no in feitos:
                return
            visitando.add(no)
            for v in grafo.get(no, ()):
                dfs(v, caminho + [no])
            visitando.discard(no)
            feitos.add(no)
        for n in grafo:
            dfs(n, [])
