"""Adaptador do Auth0 (SIMULADO).

Responsabilidades do provedor de identidade: guardar credenciais (senha nunca fica na
tabela Usuario), emitir/validar tokens e assinar tokens curtos (redefinição de senha, 2FA).
O armazenamento é um SQLite separado para reforçar que é um sistema externo.
"""
import hashlib
import sqlite3
import time

import jwt
from werkzeug.security import check_password_hash, generate_password_hash

from backend import config
from backend.integracoes import vault_adapter as vault

EMISSOR = "auth0-simulado"


def _con():
    c = sqlite3.connect(str(config.caminho("auth0_simulado.db")), timeout=15)
    c.execute("CREATE TABLE IF NOT EXISTS credenciais (usuario_id INTEGER PRIMARY KEY, senha_hash TEXT NOT NULL)")
    return c


def registrar_credencial(usuario_id, senha):
    with _con() as c:
        c.execute("INSERT OR REPLACE INTO credenciais VALUES (?, ?)", (usuario_id, generate_password_hash(senha)))


alterar_senha = registrar_credencial


def verificar_credencial(usuario_id, senha):
    with _con() as c:
        linha = c.execute("SELECT senha_hash FROM credenciais WHERE usuario_id=?", (usuario_id,)).fetchone()
    return bool(linha) and check_password_hash(linha[0], senha)


def selo_credencial(usuario_id):
    """Muda sempre que a senha muda; invalida links antigos de redefinição."""
    with _con() as c:
        linha = c.execute("SELECT senha_hash FROM credenciais WHERE usuario_id=?", (usuario_id,)).fetchone()
    return hashlib.sha256((linha[0] if linha else "").encode()).hexdigest()[:12]


def remover_credencial(usuario_id):
    with _con() as c:
        c.execute("DELETE FROM credenciais WHERE usuario_id=?", (usuario_id,))


def _codificar(payload, minutos):
    agora = int(time.time())
    payload = {**payload, "iss": EMISSOR, "iat": agora, "exp": agora + minutos * 60}
    return jwt.encode(payload, vault.obter_segredo("auth0_jwt"), algorithm="HS256")


def _decodificar(token):
    try:
        return jwt.decode(token, vault.obter_segredo("auth0_jwt"), algorithms=["HS256"], issuer=EMISSOR)
    except jwt.PyJWTError:
        return None


def emitir_token(usuario_id, tipo, minutos=180):
    return _codificar({"sub": str(usuario_id), "tipo": tipo, "fin": "acesso"}, minutos)


def validar_token(token):
    """Valida o token de acesso a cada requisição (antes das regras de negócio)."""
    if not token:
        return None
    dados = _decodificar(token)
    return dados if dados and dados.get("fin") == "acesso" else None


def assinar(payload, finalidade, minutos):
    return _codificar({**payload, "fin": finalidade}, minutos)


def verificar(token, finalidade):
    dados = _decodificar(token or "")
    return dados if dados and dados.get("fin") == finalidade else None
