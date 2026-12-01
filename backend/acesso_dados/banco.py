"""Conexão, transações e migrações.

PostgreSQL (produção, Render) quando DATABASE_URL está definida; caso contrário SQLite local
(desenvolvimento e testes). O SQL das repositórios usa o estilo `?` e é traduzido aqui.
"""
import re
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from backend import config

_tl = threading.local()
_PASTA_MIGRACOES = Path(__file__).resolve().parent.parent / "migrations"
CHAVE_TRAVA_MIGRACAO = 727001
CHAVE_TRAVA_DEMO = 727002


class IntegridadeViolada(Exception):
    """Violação de unicidade/chave/restrição."""


def _normalizar(valor):
    if isinstance(valor, datetime):
        return valor.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, memoryview):
        return bytes(valor)
    return valor


def _como_dict(linha):
    if linha is None:
        return None
    return {k: _normalizar(linha[k]) for k in (linha.keys() if hasattr(linha, "keys") else ())}


class Conexao:
    """Envolve a conexão nativa e unifica SQLite/PostgreSQL."""

    def __init__(self, bruta, postgres, abrir):
        self.bruta, self.postgres, self._abrir = bruta, postgres, abrir
        self.em_transacao = False

    # --- execução ---
    def _traduzir(self, sql):
        return sql.replace("?", "%s") if self.postgres else sql

    def _erros_integridade(self):
        if self.postgres:
            import psycopg
            return (psycopg.IntegrityError,)
        return (sqlite3.IntegrityError,)

    def execute(self, sql, params=()):
        sql = self._traduzir(sql)
        try:
            return self._rodar(sql, params)
        except self._erros_integridade() as e:
            raise IntegridadeViolada(str(e)) from e
        except Exception as e:
            # Conexão derrubada (ex.: ociosa no Render): reabre e repete, mas só fora de transação.
            if self.postgres and not self.em_transacao and (self.bruta.closed or self.bruta.broken):
                self.bruta = self._abrir()
                return self._rodar(sql, params)
            raise e

    def _rodar(self, sql, params):
        return self.bruta.execute(sql, params)

    def inserir(self, sql, params=()):
        """INSERT em tabela com coluna `id`; devolve o id gerado."""
        return self.execute(sql + " RETURNING id", params).fetchone()["id"]

    def um(self, sql, params=()):
        return _como_dict(self.execute(sql, params).fetchone())

    def todos(self, sql, params=()):
        return [_como_dict(l) for l in self.execute(sql, params).fetchall()]

    def fechar(self):
        try:
            self.bruta.close()
        except Exception:
            pass


def _identificador():
    return config.DATABASE_URL if config.usa_postgres() else str(config.caminho("cherish.db"))


def _abrir_sqlite(caminho):
    c = sqlite3.connect(caminho, isolation_level=None, timeout=15)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.execute("PRAGMA journal_mode=WAL")
    return c


def _abrir_postgres(url):
    import psycopg
    from psycopg.rows import dict_row
    return psycopg.connect(url, autocommit=True, row_factory=dict_row, connect_timeout=10,
                           keepalives=1, keepalives_idle=30, keepalives_interval=10, keepalives_count=5)


def conexao():
    ident = _identificador()
    conns = getattr(_tl, "conns", None)
    if conns is None:
        conns = _tl.conns = {}
    c = conns.get(ident)
    if c is not None and c.postgres and c.bruta.closed:
        c = None
    if c is None:
        pg = config.usa_postgres()
        abrir = (lambda: _abrir_postgres(ident)) if pg else (lambda: _abrir_sqlite(ident))
        c = conns[ident] = Conexao(abrir(), pg, abrir)
    return c


def fechar_conexoes():
    for c in getattr(_tl, "conns", {}).values():
        c.fechar()
    _tl.conns = {}


@contextmanager
def transacao():
    """Transação atômica. Aninhada, participa da transação externa."""
    c = conexao()
    if c.em_transacao:
        yield c
        return
    c.em_transacao = True
    try:
        if c.postgres:
            with c.bruta.transaction():  # BEGIN/COMMIT (ROLLBACK em caso de erro) do psycopg
                yield c
        else:
            c.bruta.execute("BEGIN IMMEDIATE")
            try:
                yield c
                c.bruta.execute("COMMIT")
            except BaseException:
                c.bruta.execute("ROLLBACK")
                raise
    finally:
        c.em_transacao = False


@contextmanager
def trava_global(chave):
    """Exclusão mútua entre processos/workers (migrações, carga de demonstração). No SQLite não faz nada."""
    c = conexao()
    if not c.postgres:
        yield
        return
    c.execute("SELECT pg_advisory_lock(?)", (chave,))
    try:
        yield
    finally:
        c.execute("SELECT pg_advisory_unlock(?)", (chave,))


def executar(sql, params=()):
    return conexao().execute(sql, params)


def inserir(sql, params=()):
    return conexao().inserir(sql, params)


def um(sql, params=()):
    return conexao().um(sql, params)


def todos(sql, params=()):
    return conexao().todos(sql, params)


# ---------------- migrações ----------------
_TOKENS_SQLITE = {"{PK}": "INTEGER PRIMARY KEY AUTOINCREMENT", "{TS}": "TEXT",
                  "{NOW}": "(datetime('now','localtime'))", "{REAL}": "REAL", "{BLOB}": "BLOB"}
_TOKENS_POSTGRES = {"{PK}": "SERIAL PRIMARY KEY", "{TS}": "TIMESTAMP",
                    "{NOW}": "(now() AT TIME ZONE 'America/Fortaleza')", "{REAL}": "DOUBLE PRECISION", "{BLOB}": "BYTEA"}


def _renderizar(sql, postgres):
    for k, v in (_TOKENS_POSTGRES if postgres else _TOKENS_SQLITE).items():
        sql = sql.replace(k, v)
    return sql


def listar_tabelas():
    c = conexao()
    if c.postgres:
        return [r["tablename"] for r in c.todos("SELECT tablename FROM pg_tables WHERE schemaname = current_schema()")]
    return [r["name"] for r in c.todos("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]


def migrar():
    with trava_global(CHAVE_TRAVA_MIGRACAO):
        c = conexao()
        c.execute("CREATE TABLE IF NOT EXISTS schema_migrations (versao TEXT PRIMARY KEY, aplicada_em TEXT)")
        aplicadas = {r["versao"] for r in c.todos("SELECT versao FROM schema_migrations")}
        for arq in sorted(_PASTA_MIGRACOES.glob("*.sql")):
            if arq.name in aplicadas:
                continue
            sql = _renderizar(arq.read_text(encoding="utf-8"), c.postgres)
            if c.postgres:  # DDL transacional: a migração aplica inteira ou nada
                with transacao() as t:
                    t.bruta.execute(sql)
                    t.execute("INSERT INTO schema_migrations (versao, aplicada_em) VALUES (?, ?)",
                              (arq.name, config.agora().isoformat()))
            else:
                c.bruta.executescript(sql)
                c.execute("INSERT INTO schema_migrations (versao, aplicada_em) VALUES (?, ?)",
                          (arq.name, config.agora().isoformat()))


def limpar_dados():
    """Apaga todos os dados mantendo o esquema (usado nos testes)."""
    c = conexao()
    tabelas = [t for t in listar_tabelas() if t != "schema_migrations"]
    if c.postgres:
        c.execute("TRUNCATE " + ", ".join(tabelas) + " RESTART IDENTITY CASCADE")
    else:
        for t in tabelas:
            c.execute(f"DELETE FROM {t}")
