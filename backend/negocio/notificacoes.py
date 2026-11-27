"""Avisos aos vendedores e e-mails transacionais (via Postmark)."""
from backend.acesso_dados import repositorio_notificacoes as repo
from backend.integracoes import postmark_adapter
from backend.negocio import validacoes


def notificar_vendedor(vendedor_id, pedido_id, mensagem):
    repo.criar(vendedor_id, pedido_id, mensagem)


def listar(usuario_id, marcar_lidas=True):
    itens = repo.listar(usuario_id)
    if marcar_lidas:
        repo.marcar_lidas(usuario_id)
    return itens


def contar_nao_lidas(usuario_id):
    return repo.contar_nao_lidas(usuario_id)


def enviar_recibo(comprador, pedido_id, itens, endereco):
    linhas = [f"- {i['quantidade']}x {i['produto_nome']} ({i['loja']}): "
              f"{validacoes.brl(i['preco_unitario_centavos'] * i['quantidade'])}" for i in itens]
    total = sum(i["preco_unitario_centavos"] * i["quantidade"] for i in itens)
    corpo = (f"Olá, {comprador['nome']}!\n\nRecebemos o pagamento do pedido #{pedido_id}.\n\n" + "\n".join(linhas) +
             f"\n\nTotal: {validacoes.brl(total)}\nEntrega em: {endereco}\n\nAcompanhe em 'Meus Pedidos'.\nEquipe Cherish")
    postmark_adapter.enviar(comprador["email"], f"Recibo do pedido #{pedido_id}", corpo)


def enviar_link_redefinicao(email, nome, link):
    postmark_adapter.enviar(email, "Redefinição de senha - Cherish",
                            f"Olá, {nome}.\n\nPara criar uma nova senha acesse (válido por 30 minutos):\n{link}\n\n"
                            "Se você não pediu isso, ignore este e-mail.")


def enviar_codigo_2fa(usuario, codigo):
    postmark_adapter.enviar(usuario["email"], "Seu código de verificação - Cherish",
                            f"Seu código de verificação é {codigo}. Ele vale por 5 minutos.")


def emails_do_usuario(email):
    """Caixa de saída simulada do Postmark (apenas para a página de demonstração)."""
    return postmark_adapter.listar(email)
