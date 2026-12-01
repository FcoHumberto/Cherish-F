"""Carrinho, pedidos, rastreio e reembolso (CMP05)."""
from datetime import timedelta

from backend import config
from backend.acesso_dados import banco
from backend.acesso_dados import repositorio_carrinho as carrinho_repo
from backend.acesso_dados import repositorio_pedidos as repo
from backend.acesso_dados import repositorio_produtos as produtos_repo
from backend.negocio import enderecos, notificacoes, produtos
from backend.negocio.erros import (Conflito, DadosInvalidos, EstoqueInsuficiente, NaoEncontrado, SemPermissao)

# Rota simulada de entrega (usada pelo simulador de transportadora)
_ROTA_BASE = [("SP", "São Paulo", "Centro de distribuição"), ("MG", "Contagem", "Hub regional"),
              ("BA", "Feira de Santana", "Hub regional"), ("CE", "Fortaleza", "Centro de triagem")]


# ---------- carrinho (RF18, RF34) ----------
def listar_carrinho(uid):
    itens = carrinho_repo.listar(uid)
    for i in itens:
        i["preco_final"] = produtos.preco_final(i)
        i["subtotal"] = i["preco_final"] * i["quantidade"]
    return {"itens": itens, "total": sum(i["subtotal"] for i in itens)}


def contar_carrinho(uid):
    return carrinho_repo.contar(uid)


def adicionar_ao_carrinho(usuario, produto_id, quantidade=1):
    p = produtos_repo.obter(produto_id)
    if not p or p["status"] != "ativo":
        raise NaoEncontrado("Produto não encontrado.")
    if p["vendedor_id"] == usuario["id"]:
        raise Conflito("Você não pode comprar o seu próprio produto.")
    try:
        quantidade = int(quantidade)
    except (TypeError, ValueError):
        quantidade = 0
    if quantidade < 1:
        raise DadosInvalidos("Informe uma quantidade válida.")
    atual = carrinho_repo.obter_por_produto(usuario["id"], produto_id)
    total = quantidade + (atual["quantidade"] if atual else 0)
    if total > p["estoque"]:
        raise EstoqueInsuficiente(f"Estoque insuficiente: restam {p['estoque']} unidade(s).")
    carrinho_repo.definir(usuario["id"], produto_id, total)


def remover_do_carrinho(uid, item_id):
    if not carrinho_repo.remover(uid, item_id):
        raise NaoEncontrado("Item não encontrado no carrinho.")


# ---------- compra ----------
def itens_para_compra(uid):
    """Valida o carrinho e devolve o 'instantâneo' dos itens com o preço do momento."""
    carrinho = listar_carrinho(uid)
    if not carrinho["itens"]:
        raise DadosInvalidos("Seu carrinho está vazio.")
    snapshot = []
    for i in carrinho["itens"]:
        if i["status"] != "ativo" or i["quantidade"] > i["estoque"]:
            raise EstoqueInsuficiente(f"'{i['nome']}' não tem estoque suficiente. Ajuste o carrinho.")
        snapshot.append({"produto_id": i["produto_id"], "nome": i["nome"], "quantidade": i["quantidade"],
                         "preco_unitario_centavos": i["preco_final"], "loja": i["loja"]})
    return snapshot, carrinho["total"]


def registrar_pedido(conn, comprador_id, itens, endereco):
    """Cria o pedido e baixa o estoque na MESMA transação (7.7: compras simultâneas)."""
    pedido_id = repo.criar_pedido(conn, comprador_id, endereco)
    bairro, cidade, uf = enderecos.partes(endereco)
    previsao = (config.agora() + timedelta(days=5)).strftime("%d/%m/%Y %H:%M")
    estado, cid, local = _ROTA_BASE[0]
    for i in sorted(itens, key=lambda x: x["produto_id"]):  # ordem fixa evita deadlock entre compras simultâneas
        if not produtos_repo.baixar_estoque(conn, i["produto_id"], i["quantidade"]):
            raise EstoqueInsuficiente(f"Estoque insuficiente para '{i['nome']}'.")
        repo.criar_item(conn, pedido_id, i["produto_id"], i["preco_unitario_centavos"], i["quantidade"],
                        estado, cid, local, previsao)
    return pedido_id


# ---------- Meus Pedidos (RF23, RF24) ----------
def _decorar_item(i):
    i["total"] = i["preco_unitario_centavos"] * i["quantidade"]
    return i


def listar_pedidos(uid):
    return [_decorar_item(i) for i in repo.itens_do_comprador(uid)]


def detalhes(uid, item_id):
    i = repo.obter_item(item_id)
    if not i:
        raise NaoEncontrado("Pedido não encontrado.")
    if i["comprador_id"] != uid:
        raise SemPermissao("Este pedido pertence a outro usuário.")  # RN09
    return _decorar_item(i)


def _atualizar_status(item_id):
    """RN05: 'Entregue' só após a confirmação do vendedor E do comprador."""
    repo.marcar_entregue_se_confirmado(item_id)


def confirmar_recebimento(uid, item_id):
    """Botão do COMPRADOR: confirma que recebeu o produto."""
    i = detalhes(uid, item_id)
    if i["status"] != "Pendente":
        raise Conflito("Este pedido não está pendente.")
    if i["cliente_confirmou"]:
        raise Conflito("Você já confirmou o recebimento deste pedido.")
    repo.atualizar_item(item_id, cliente_confirmou=1)
    _atualizar_status(item_id)
    return repo.obter_item(item_id)["status"]


def confirmar_entrega_vendedor(vendedor_id, item_id):
    """Botão do VENDEDOR: confirma que entregou o produto (mesma lógica do botão do comprador)."""
    i = repo.obter_item(item_id)
    if not i:
        raise NaoEncontrado("Pedido não encontrado.")
    if i["vendedor_id"] != vendedor_id:
        raise SemPermissao("Este pedido não pertence à sua loja.")  # RN09
    if i["status"] != "Pendente":
        raise Conflito("Este pedido não está pendente.")
    if i["vendedor_confirmou"]:
        raise Conflito("Você já confirmou a entrega deste pedido.")
    repo.atualizar_item(item_id, vendedor_confirmou=1)
    _atualizar_status(item_id)
    return repo.obter_item(item_id)["status"]


# ---------- reembolso (RF25, RN02) ----------
def solicitar_reembolso(uid, item_id):
    i = detalhes(uid, item_id)
    if i["status"] != "Perdido":
        raise Conflito("O reembolso só pode ser solicitado para produtos com status 'Perdido'.")
    try:
        with banco.transacao():
            repo.criar_reembolso(item_id)
            repo.atualizar_item(item_id, status="Reembolso solicitado")
    except banco.IntegridadeViolada:
        raise Conflito("O reembolso deste produto já foi solicitado.")
    notificacoes.notificar_vendedor(i["vendedor_id"], i["pedido_id"],
                                    f"Reembolso solicitado para '{i['produto_nome']}' (pedido #{i['pedido_id']}).")
    return {"pedidoId": item_id, "status": "Reembolso solicitado"}


def conceder_reembolso(vendedor_id, item_id):
    i = repo.obter_item(item_id)
    if not i:
        raise NaoEncontrado("Pedido não encontrado.")
    if i["vendedor_id"] != vendedor_id:
        raise SemPermissao("Este item não pertence à sua loja.")
    if i["reembolso_status"] != "solicitado":
        raise Conflito("Não há reembolso pendente neste item.")
    repo.atualizar_reembolso(item_id, "concedido")


# ---------- simulador de transportadora (demonstração) ----------
def _rota(i):
    bairro, cidade, uf = enderecos.partes(i["endereco_entrega"])
    return _ROTA_BASE + [(uf, cidade, bairro)]


def simular_logistica(uid, item_id, acao):
    i = detalhes(uid, item_id)
    if i["status"] != "Pendente":
        raise Conflito("Só é possível simular pedidos pendentes.")
    if acao == "avancar":
        rota = _rota(i)
        atual = (i["estado"], i["cidade"], i["bairro"])
        idx = rota.index(atual) if atual in rota else 0
        if idx + 1 < len(rota):
            e, c, b = rota[idx + 1]
            repo.atualizar_item(item_id, estado=e, cidade=c, bairro=b)
    elif acao == "perdido":
        repo.atualizar_item(item_id, status="Perdido")
    else:
        raise DadosInvalidos("Ação desconhecida.")
