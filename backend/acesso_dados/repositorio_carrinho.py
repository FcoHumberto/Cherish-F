from backend.acesso_dados import banco


def listar(uid):
    return banco.todos(
        "SELECT c.id, c.produto_id, c.quantidade, p.nome, p.preco_centavos, p.promocao_percentual, p.estoque, "
        "p.vendedor_id, p.imagens_json, p.status, u.nome AS loja FROM itens_carrinho c "
        "JOIN produtos p ON p.id=c.produto_id JOIN usuarios u ON u.id=p.vendedor_id WHERE c.usuario_id=? ORDER BY c.id", (uid,))


def obter_por_produto(uid, pid):
    return banco.um("SELECT * FROM itens_carrinho WHERE usuario_id=? AND produto_id=?", (uid, pid))


def definir(uid, pid, quantidade):
    banco.executar("INSERT INTO itens_carrinho (usuario_id,produto_id,quantidade) VALUES (?,?,?) "
                   "ON CONFLICT(usuario_id,produto_id) DO UPDATE SET quantidade=excluded.quantidade", (uid, pid, quantidade))


def remover(uid, item_id):
    return banco.executar("DELETE FROM itens_carrinho WHERE id=? AND usuario_id=?", (item_id, uid)).rowcount


def limpar(uid):
    banco.executar("DELETE FROM itens_carrinho WHERE usuario_id=?", (uid,))


def contar(uid):
    return banco.um("SELECT COUNT(*) AS n FROM itens_carrinho WHERE usuario_id=?", (uid,))["n"]
