from backend.acesso_dados import banco


def criar(vendedor_id, pedido_id, mensagem):
    banco.executar("INSERT INTO notificacoes (vendedor_id,pedido_id,mensagem) VALUES (?,?,?)", (vendedor_id, pedido_id, mensagem))


def listar(vendedor_id, limite=50):
    return banco.todos("SELECT * FROM notificacoes WHERE vendedor_id=? ORDER BY id DESC LIMIT ?", (vendedor_id, limite))


def contar_nao_lidas(vendedor_id):
    return banco.um("SELECT COUNT(*) AS n FROM notificacoes WHERE vendedor_id=? AND lida=0", (vendedor_id,))["n"]


def marcar_lidas(vendedor_id):
    banco.executar("UPDATE notificacoes SET lida=1 WHERE vendedor_id=?", (vendedor_id,))
