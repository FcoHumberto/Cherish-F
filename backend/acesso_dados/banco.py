"""Conexão, transações e migrações (SQLite no protótipo; PostgreSQL em produção)."""
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

from backend import config

_tl = threading.local()


class IntegridadeViolada(Exception):
    """Violação de unicidade/chave/restrição."""


def conexao():
    caminho = str(config.caminho("cherish.db"))
    conns = getattr(_tl, "conns", None)
    if conns is None:
        conns = _tl.conns = {}
    c = conns.get(caminho)
    if c is None:
        c = sqlite3.connect(caminho, isolation_level=None, timeout=15)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA journal_mode=WAL")
        conns[caminho] = c
    return c


def fechar_conexoes():
    for c in getattr(_tl, "conns", {}).values():
        c.close()
    _tl.conns = {}


@contextmanager
def transacao():
    c = conexao()
    if c.in_transaction:
        yield c
        return
    c.execute("BEGIN IMMEDIATE")
    try:
        yield c
        c.execute("COMMIT")
    except BaseException:
        c.execute("ROLLBACK")
        raise


def executar(sql, params=()):
    try:
        return conexao().execute(sql, params)
    except sqlite3.IntegrityError as e:
        raise IntegridadeViolada(str(e)) from e


def um(sql, params=()):
    linha = executar(sql, params).fetchone()
    return dict(linha) if linha else None


def todos(sql, params=()):
    return [dict(l) for l in executar(sql, params).fetchall()]


def migrar():
    c = conexao()
    c.execute("CREATE TABLE IF NOT EXISTS schema_migrations (versao TEXT PRIMARY KEY, aplicada_em TEXT)")
    aplicadas = {r[0] for r in c.execute("SELECT versao FROM schema_migrations")}
    pasta = Path(__file__).resolve().parent.parent / "migrations"
    for arq in sorted(pasta.glob("*.sql")):
        if arq.name not in aplicadas:
            c.executescript(arq.read_text(encoding="utf-8"))
            c.execute("INSERT INTO schema_migrations VALUES (?, datetime('now'))", (arq.name,))
