"""Funções orientadas a eventos (CMP08): recibo, aviso ao vendedor e expiração do PIX."""
from backend.acesso_dados import repositorio_pedidos, repositorio_usuarios
from backend.negocio import notificacoes, pagamentos


def compra_concluida(payload):
    """RF13 e RF22: envia o recibo ao comprador e avisa cada vendedor (sem bloquear o pedido)."""
    itens = repositorio_pedidos.itens_do_pedido(payload["pedido_id"])
    if not itens:
        return
    comprador = repositorio_usuarios.obter(itens[0]["comprador_id"])
    notificacoes.enviar_recibo(comprador, payload["pedido_id"], itens, itens[0]["endereco_entrega"])
    for item in itens:
        notificacoes.notificar_vendedor(
            item["vendedor_id"], payload["pedido_id"],
            f"Novo pedido #{payload['pedido_id']}: {item['quantidade']}x {item['produto_nome']}.")


def expirar_pix(payload):
    """RF21.3: PIX não pago em 10 minutos devolve os itens ao carrinho."""
    pagamentos.expirar_pagamento(payload["pagamento_id"])


HANDLERS = {"compra_concluida": compra_concluida, "expirar_pix": expirar_pix}
