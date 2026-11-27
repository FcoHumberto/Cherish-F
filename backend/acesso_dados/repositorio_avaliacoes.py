from backend.acesso_dados import banco


def criar(produto_id, usuario_id, nota, comentario, exibir_nome):
    return banco.executar("INSERT INTO avaliacoes (produto_id,usuario_id,nota,comentario,exibir_nome) VALUES (?,?,?,?,?)",
                          (produto_id, usuario_id, nota, comentario, int(exibir_nome))).lastrowid


def listar(produto_id):
    return banco.todos("SELECT a.*, u.nome AS autor FROM avaliacoes a JOIN usuarios u ON u.id=a.usuario_id "
                       "WHERE a.produto_id=? ORDER BY a.id DESC", (produto_id,))


def existe(produto_id, usuario_id):
    return banco.um("SELECT 1 AS x FROM avaliacoes WHERE produto_id=? AND usuario_id=?", (produto_id, usuario_id)) is not None
