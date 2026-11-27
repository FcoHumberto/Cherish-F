from backend.acesso_dados import banco
from backend.integracoes import vault_adapter as vault


def _hidratar(l):
    if not l:
        return None
    l["telefone"] = vault.decifrar(l.pop("telefone_cif"))
    l["endereco_padrao"] = vault.decifrar(l.pop("endereco_cif") or "")
    return l


def criar(nome, email, telefone, tipo, endereco):
    cur = banco.executar(
        "INSERT INTO usuarios (nome, email, telefone_cif, tipo, endereco_cif) VALUES (?,?,?,?,?)",
        (nome, email, vault.cifrar(telefone), tipo, vault.cifrar(endereco or "")))
    return cur.lastrowid


def obter(uid):
    return _hidratar(banco.um("SELECT * FROM usuarios WHERE id=?", (uid,)))


def obter_por_email(email):
    return _hidratar(banco.um("SELECT * FROM usuarios WHERE email=?", (email,)))


def atualizar(uid, **campos):
    mapa = {"telefone": "telefone_cif", "endereco_padrao": "endereco_cif"}
    cols, vals = [], []
    for k, v in campos.items():
        if k not in ("nome", "email", "telefone", "tipo", "endereco_padrao", "foto"):
            raise ValueError(k)
        cols.append(f"{mapa.get(k, k)}=?")
        vals.append(vault.cifrar(v) if k in mapa else v)
    if cols:
        banco.executar(f"UPDATE usuarios SET {', '.join(cols)} WHERE id=?", (*vals, uid))


def anonimizar(uid):
    """Exclusão de conta preservando a integridade do histórico de pedidos."""
    with banco.transacao():
        banco.executar("UPDATE usuarios SET nome='Usuário removido', email=?, telefone_cif='', endereco_cif='', "
                       "foto=NULL, status='excluido' WHERE id=?", (f"removido-{uid}@cherish.invalid", uid))
        for tabela in ("preferencias_usuario", "itens_carrinho", "acessos_recentes", "notificacoes"):
            col = "vendedor_id" if tabela == "notificacoes" else "usuario_id"
            banco.executar(f"DELETE FROM {tabela} WHERE {col}=?", (uid,))
        banco.executar("DELETE FROM avaliacoes WHERE usuario_id=?", (uid,))
        banco.executar("UPDATE produtos SET status='inativo' WHERE vendedor_id=?", (uid,))
