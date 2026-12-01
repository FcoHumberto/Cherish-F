import json

from backend.acesso_dados import banco


def _h(l):
    if l:
        l["itens"] = json.loads(l.pop("itens_json"))
    return l


def criar(conn, usuario_id, forma, status, valor, referencia, itens, endereco, pix_codigo=None, expira_em=None):
    return conn.inserir(
        "INSERT INTO pagamentos (usuario_id,forma,status,valor_centavos,referencia_stripe,itens_json,endereco_entrega,pix_codigo,expira_em) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (usuario_id, forma, status, valor, referencia, json.dumps(itens), endereco, pix_codigo, expira_em))


def obter(pid):
    return _h(banco.um("SELECT * FROM pagamentos WHERE id=?", (pid,)))


def obter_por_referencia(ref):
    return _h(banco.um("SELECT * FROM pagamentos WHERE referencia_stripe=?", (ref,)))


def definir_status(conn, pid, status, pedido_id=None):
    conn.execute("UPDATE pagamentos SET status=?, pedido_id=COALESCE(?, pedido_id) WHERE id=?", (status, pedido_id, pid))


def transicionar(conn, pid, de, para):
    """Troca o status de forma atômica (só se ainda estiver em `de`). True se esta chamada venceu a corrida."""
    return conn.execute("UPDATE pagamentos SET status=? WHERE id=? AND status=?", (para, pid, de)).rowcount == 1


def pix_vencidos(agora):
    return [_h(l) for l in banco.todos("SELECT * FROM pagamentos WHERE forma='pix' AND status='pendente' AND expira_em<=?", (agora,))]


def registrar_evento(id_evento):
    """True se o evento é novo; False se duplicado (idempotência)."""
    try:
        banco.executar("INSERT INTO eventos_stripe (id_evento) VALUES (?)", (id_evento,))
        return True
    except banco.IntegridadeViolada:
        return False
