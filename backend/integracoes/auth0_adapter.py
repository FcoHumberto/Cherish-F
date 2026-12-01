"""Adaptador do Auth0 (SIMULADO).

Responsabilidades do provedor de identidade: guardar credenciais (senha nunca fica na
tabela Usuario), emitir/validar tokens e assinar tokens curtos (redefinição de senha, 2FA).
As credenciais ficam na tabela `credenciais_auth0` (isolada da tabela de usuários), no mesmo PostgreSQL,
para sobreviver a novos deploys. Num ambiente real, este adaptador chama o Auth0.
"""
import hashlib
import time

import jwt
from werkzeug.security import check_password_hash, generate_password_hash

from backend.acesso_dados import banco
from backend.integracoes import vault_adapter as vault

EMISSOR = "auth0-simulado"


def registrar_credencial(usuario_id, senha):
    banco.executar("INSERT INTO credenciais_auth0 (usuario_id, senha_hash) VALUES (?, ?) "
                   "ON CONFLICT (usuario_id) DO UPDATE SET senha_hash = excluded.senha_hash",
                   (usuario_id, generate_password_hash(senha)))


alterar_senha = registrar_credencial


def _hash(usuario_id):
    linha = banco.um("SELECT senha_hash FROM credenciais_auth0 WHERE usuario_id = ?", (usuario_id,))
    return linha["senha_hash"] if linha else None


def verificar_credencial(usuario_id, senha):
    h = _hash(usuario_id)
    return bool(h) and check_password_hash(h, senha)


def selo_credencial(usuario_id):
    """Muda sempre que a senha muda; invalida links antigos de redefinição."""
    return hashlib.sha256((_hash(usuario_id) or "").encode()).hexdigest()[:12]


def remover_credencial(usuario_id):
    banco.executar("DELETE FROM credenciais_auth0 WHERE usuario_id = ?", (usuario_id,))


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


def importar_legado():
    """Traz as senhas do antigo `dados/auth0_simulado.db` (versão anterior, em SQLite) para a tabela do banco."""
    import sqlite3
    from backend import config
    arq = config.DADOS_DIR / "auth0_simulado.db"
    if not arq.is_file() or banco.um("SELECT 1 AS x FROM credenciais_auth0 LIMIT 1"):
        return 0
    with sqlite3.connect(str(arq)) as c:
        try:
            linhas = c.execute("SELECT usuario_id, senha_hash FROM credenciais").fetchall()
        except sqlite3.Error:
            return 0
    for uid, h in linhas:
        banco.executar("INSERT INTO credenciais_auth0 (usuario_id, senha_hash) VALUES (?, ?) ON CONFLICT (usuario_id) DO NOTHING", (uid, h))
    return len(linhas)
