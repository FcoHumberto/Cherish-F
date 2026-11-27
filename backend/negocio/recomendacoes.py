"""Recomendações por histórico e 'Acessados recentemente' (CMP04, RF16 e RF26)."""
from backend.acesso_dados import repositorio_acessos as acessos
from backend.acesso_dados import repositorio_pedidos as pedidos_repo
from backend.acesso_dados import repositorio_produtos as produtos_repo
from backend.negocio import contas, produtos


def registrar_acesso(uid, pid):
    acessos.registrar(uid, pid)


def acessados_recentes(uid):
    return [produtos._decorar(p) for p in acessos.listar(uid)]


def recomendar(uid, limite=8):
    """Sugere produtos da mesma loja ou categoria dos itens de 'Meus Pedidos' e 'Acessados'."""
    if not contas.obter_preferencias(uid)["recomendacoes_historico"]:
        return None  # seção não aparece quando a opção está desligada
    base = acessos.listar(uid)
    ids = {p["id"] for p in base}
    vendedores = {p["vendedor_id"] for p in base}
    categorias = {p["categoria"] for p in base}
    for i in pedidos_repo.itens_do_comprador(uid):
        p = produtos_repo.obter(i["produto_id"])
        if p:
            ids.add(p["id"])
            vendedores.add(p["vendedor_id"])
            categorias.add(p["categoria"])
    return [produtos._decorar(p) for p in produtos_repo.similares(vendedores, categorias, ids, limite)
            if p["vendedor_id"] != uid]
