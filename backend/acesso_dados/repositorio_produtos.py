import json

from backend.acesso_dados import banco

_BASE = ("SELECT p.*, u.nome AS loja, "
         "(SELECT ROUND(AVG(nota),1) FROM avaliacoes a WHERE a.produto_id=p.id) AS nota_media, "
         "(SELECT COUNT(*) FROM avaliacoes a WHERE a.produto_id=p.id) AS total_avaliacoes "
         "FROM produtos p JOIN usuarios u ON u.id=p.vendedor_id ")


def _h(l):
    if l:
        l["imagens"] = json.loads(l.pop("imagens_json"))
    return l


def criar(vendedor_id, nome, descricao, categoria, preco, promocao, estoque, imagens):
    return banco.inserir(
        "INSERT INTO produtos (vendedor_id,nome,descricao,categoria,preco_centavos,promocao_percentual,estoque,imagens_json) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (vendedor_id, nome, descricao, categoria, preco, promocao, estoque, json.dumps(imagens)))


def adicionar_comprovante(produto_id, tipo, referencia):
    banco.executar("INSERT INTO comprovantes_produto (produto_id,tipo,referencia) VALUES (?,?,?)",
                   (produto_id, tipo, referencia))


def obter(pid):
    return _h(banco.um(_BASE + "WHERE p.id=?", (pid,)))


def atualizar(pid, **campos):
    cols, vals = [], []
    for k, v in campos.items():
        if k not in ("nome", "descricao", "categoria", "preco_centavos", "promocao_percentual", "estoque", "status", "imagens"):
            raise ValueError(k)
        if k == "imagens":
            k, v = "imagens_json", json.dumps(v)
        cols.append(f"{k}=?")
        vals.append(v)
    banco.executar(f"UPDATE produtos SET {', '.join(cols)} WHERE id=?", (*vals, pid))


def listar(q="", categoria="", limite=12, deslocamento=0):
    filtro = "WHERE p.status='ativo' AND (?='' OR lower(p.nome) LIKE ? OR lower(p.descricao) LIKE ?) AND (?='' OR p.categoria=?)"
    like = f"%{q.lower()}%"
    params = (q, like, like, categoria, categoria)
    total = banco.um("SELECT COUNT(*) AS n FROM produtos p " + filtro, params)["n"]
    itens = [_h(l) for l in banco.todos(_BASE + filtro + " ORDER BY p.id DESC LIMIT ? OFFSET ?",
                                         (*params, limite, deslocamento))]
    return itens, total


def listar_por_vendedor(vendedor_id):
    return [_h(l) for l in banco.todos(_BASE + "WHERE p.vendedor_id=? AND p.status!='inativo' ORDER BY p.id DESC", (vendedor_id,))]


def contar_pendentes(produto_id):
    return banco.um("SELECT COUNT(*) AS n FROM itens_pedido WHERE produto_id=? AND status='Pendente'", (produto_id,))["n"]


def baixar_estoque(conn, produto_id, quantidade):
    """Baixa atômica: só ocorre se houver estoque suficiente."""
    return conn.execute("UPDATE produtos SET estoque=estoque-? WHERE id=? AND estoque>=? AND status='ativo'",
                        (quantidade, produto_id, quantidade)).rowcount == 1  # atômico também no PostgreSQL


def similares(vendedores, categorias, excluir_ids, limite=12):
    if not vendedores and not categorias:
        return []
    ex = list(excluir_ids) or [0]
    vend = list(vendedores) or [0]
    cats = list(categorias) or [""]
    marc = lambda xs: ",".join("?" * len(xs))
    sql = (_BASE + f"WHERE p.status='ativo' AND p.estoque>0 AND p.id NOT IN ({marc(ex)}) "
           f"AND (p.vendedor_id IN ({marc(vend)}) OR p.categoria IN ({marc(cats)})) "
           f"ORDER BY (CASE WHEN p.vendedor_id IN ({marc(vend)}) THEN 1 ELSE 0 END) "
           f"+ (CASE WHEN p.categoria IN ({marc(cats)}) THEN 1 ELSE 0 END) DESC, p.id DESC LIMIT ?")
    return [_h(l) for l in banco.todos(sql, (*ex, *vend, *cats, *vend, *cats, limite))]
