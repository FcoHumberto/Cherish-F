from datetime import datetime

from backend.acesso_dados import banco
from backend.acesso_dados.repositorio_produtos import _BASE, _h


def registrar(uid, pid):
    banco.executar("INSERT INTO acessos_recentes (usuario_id,produto_id,data) VALUES (?,?,?) "
                   "ON CONFLICT(usuario_id,produto_id) DO UPDATE SET data=excluded.data",
                   (uid, pid, datetime.now().isoformat(timespec="seconds")))


def listar(uid, limite=30):
    return [_h(l) for l in banco.todos(
        _BASE + "JOIN acessos_recentes a ON a.produto_id=p.id WHERE a.usuario_id=? AND p.status='ativo' "
                "ORDER BY a.data DESC LIMIT ?", (uid, limite))]
