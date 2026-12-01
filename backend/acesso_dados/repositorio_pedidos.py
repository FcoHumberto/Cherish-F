from backend.acesso_dados import banco

_ITEM = ("SELECT i.*, p.nome AS produto_nome, p.imagens_json, p.vendedor_id, u.nome AS loja, "
         "pe.comprador_id, pe.data_hora, pe.endereco_entrega, "
         "(SELECT r.status FROM reembolsos r WHERE r.item_pedido_id=i.id) AS reembolso_status "
         "FROM itens_pedido i JOIN pedidos pe ON pe.id=i.pedido_id JOIN produtos p ON p.id=i.produto_id "
         "JOIN usuarios u ON u.id=p.vendedor_id ")


def criar_pedido(conn, comprador_id, endereco):
    return conn.inserir("INSERT INTO pedidos (comprador_id, endereco_entrega) VALUES (?,?)", (comprador_id, endereco))


def criar_item(conn, pedido_id, produto_id, preco, quantidade, estado, cidade, bairro, previsao):
    return conn.inserir(
        "INSERT INTO itens_pedido (pedido_id,produto_id,preco_unitario_centavos,quantidade,estado,cidade,bairro,previsao_entrega) "
        "VALUES (?,?,?,?,?,?,?,?)", (pedido_id, produto_id, preco, quantidade, estado, cidade, bairro, previsao))


def obter_item(item_id):
    return banco.um(_ITEM + "WHERE i.id=?", (item_id,))


def itens_do_comprador(uid):
    return banco.todos(_ITEM + "WHERE pe.comprador_id=? ORDER BY i.id DESC", (uid,))


def itens_do_pedido(pedido_id):
    return banco.todos(_ITEM + "WHERE i.pedido_id=?", (pedido_id,))


def itens_do_produto(produto_id):
    return banco.todos(_ITEM + "WHERE i.produto_id=? AND i.status IN ('Pendente','Reembolso solicitado') ORDER BY i.id DESC", (produto_id,))


def entregues_do_usuario(uid, produto_id):
    return banco.um("SELECT COUNT(*) AS n FROM itens_pedido i JOIN pedidos pe ON pe.id=i.pedido_id "
                    "WHERE pe.comprador_id=? AND i.produto_id=? AND i.status='Entregue'", (uid, produto_id))["n"]


def marcar_entregue_se_confirmado(item_id):
    """RN05: só vira 'Entregue' com a confirmação do vendedor E do comprador (atômico, sem corrida)."""
    return banco.executar("UPDATE itens_pedido SET status='Entregue' WHERE id=? AND status='Pendente' "
                          "AND vendedor_confirmou=1 AND cliente_confirmou=1", (item_id,)).rowcount == 1


def atualizar_item(item_id, **campos):
    cols = ", ".join(f"{k}=?" for k in campos)
    banco.executar(f"UPDATE itens_pedido SET {cols} WHERE id=?", (*campos.values(), item_id))


def criar_reembolso(item_id):
    return banco.inserir("INSERT INTO reembolsos (item_pedido_id) VALUES (?)", (item_id,))


def atualizar_reembolso(item_id, status):
    banco.executar("UPDATE reembolsos SET status=? WHERE item_pedido_id=?", (status, item_id))
