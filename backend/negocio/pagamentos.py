"""Pagamentos por PIX e cartão via gateway (CMP05, ADR-003).

CPF, número do cartão, validade e CVV passam por aqui apenas para validação e são
repassados ao adaptador do gateway; nunca são gravados em banco nem em logs (RNF03/RN06).
"""
import json
import re
import secrets
import time
from datetime import datetime

from backend import config
from backend.acesso_dados import banco
from backend.acesso_dados import repositorio_carrinho as carrinho_repo
from backend.acesso_dados import repositorio_pagamentos as repo
from backend.integracoes import stripe_adapter as stripe
from backend.negocio import pedidos, validacoes
from backend.negocio.erros import (DadosInvalidos, EstoqueInsuficiente, NaoEncontrado, NaoAutenticado,
                                   PagamentoRecusado, SemPermissao)
from functions_python import despachante


def _validar_cartao(c):
    erros = {}
    if not validacoes.luhn(c.get("numero")):
        erros["cartao_numero"] = "Número de cartão inválido."
    m = re.fullmatch(r"(\d{2})/(\d{2})", (c.get("validade") or "").strip())
    agora = datetime.now()
    if not m or not 1 <= int(m.group(1)) <= 12 or (2000 + int(m.group(2)), int(m.group(1))) < (agora.year, agora.month):
        erros["validade"] = "Validade inválida (MM/AA)."
    if not re.fullmatch(r"\d{3,4}", (c.get("cvv") or "").strip()):
        erros["cvv"] = "CVV inválido."
    if len((c.get("nome") or "").strip()) < 3:
        erros["nome_cartao"] = "Informe o nome impresso no cartão."
    if erros:
        raise DadosInvalidos("Verifique os dados do cartão.", erros)


def resumo_recibo(uid, endereco):
    """Recibo exibido antes do pagamento (RF20)."""
    endereco = (endereco or "").strip()
    if len(endereco) < 8:
        raise DadosInvalidos("Informe o local de entrega.")
    itens, total = pedidos.itens_para_compra(uid)
    return {"itens": itens, "total": total, "endereco": endereco}


def iniciar(usuario, forma, endereco, cpf, cartao=None):
    uid = usuario["id"]
    if forma not in ("pix", "cartao"):
        raise DadosInvalidos("Escolha a forma de pagamento.")
    if not validacoes.cpf_valido(cpf):
        raise DadosInvalidos("CPF inválido.", {"cpf": "CPF inválido."})
    endereco = (endereco or "").strip()
    if len(endereco) < 8:
        raise DadosInvalidos("Informe o local de entrega.")
    if forma == "cartao":
        _validar_cartao(cartao or {})
    itens, total = pedidos.itens_para_compra(uid)
    ref = "pay_" + secrets.token_hex(10)
    res = stripe.criar_pagamento(ref, total, forma, cartao if forma == "cartao" else None)

    if forma == "cartao":
        if res["estado"] == "recusado":
            with banco.transacao() as c:
                repo.criar(c, uid, forma, "recusado", total, ref, itens, endereco)
            raise PagamentoRecusado("Pagamento recusado pela operadora. Seus itens continuam no carrinho; tente novamente.")
        with banco.transacao() as c:  # estoque + pedido + pagamento atômicos
            pid = repo.criar(c, uid, forma, "pendente", total, ref, itens, endereco)
            pedido_id = pedidos.registrar_pedido(c, uid, itens, endereco)
            repo.definir_status(c, pid, "aprovado", pedido_id)
            carrinho_repo.limpar(uid)
        despachante.publicar("compra_concluida", {"pedido_id": pedido_id})
        return repo.obter(pid)

    with banco.transacao() as c:  # PIX: itens ficam reservados fora do carrinho até pagar ou expirar
        pid = repo.criar(c, uid, forma, "pendente", total, ref, itens, endereco, res["pix_codigo"], res["expira_em"])
        carrinho_repo.limpar(uid)
    despachante.publicar("expirar_pix", {"pagamento_id": pid}) if config.EVENTOS_SINCRONOS else None
    return repo.obter(pid)


def _devolver_ao_carrinho(pag, novo_status):
    with banco.transacao() as c:
        atual = c.execute("SELECT status FROM pagamentos WHERE id=?", (pag["id"],)).fetchone()
        if atual["status"] != "pendente":
            return False
        repo.definir_status(c, pag["id"], novo_status)
        for i in pag["itens"]:
            existe = c.execute("SELECT 1 FROM produtos WHERE id=? AND status='ativo'", (i["produto_id"],)).fetchone()
            if existe:
                carrinho_repo.definir(pag["usuario_id"], i["produto_id"], i["quantidade"])
    return True


def _aprovar(pag):
    try:
        with banco.transacao() as c:
            atual = c.execute("SELECT status FROM pagamentos WHERE id=?", (pag["id"],)).fetchone()
            if atual["status"] != "pendente":  # idempotência
                return None
            pedido_id = pedidos.registrar_pedido(c, pag["usuario_id"], pag["itens"], pag["endereco_entrega"])
            repo.definir_status(c, pag["id"], "aprovado", pedido_id)
    except EstoqueInsuficiente:
        _devolver_ao_carrinho(pag, "recusado")  # estorno simulado
        return "estoque_insuficiente"
    despachante.publicar("compra_concluida", {"pedido_id": pedido_id})
    return "aprovado"


def expirar_pagamento(pagamento_id):
    pag = repo.obter(pagamento_id)
    if pag and pag["status"] == "pendente" and pag["forma"] == "pix" and pag["expira_em"] <= time.time():
        return _devolver_ao_carrinho(pag, "expirado")
    return False


def expirar_pendentes():
    return sum(1 for p in repo.pix_vencidos(time.time()) if _devolver_ao_carrinho(p, "expirado"))


def _do_usuario(uid, pagamento_id):
    pag = repo.obter(pagamento_id)
    if not pag:
        raise NaoEncontrado("Pagamento não encontrado.")
    if pag["usuario_id"] != uid:
        raise SemPermissao("Este pagamento pertence a outro usuário.")
    return pag


def obter(uid, pagamento_id):
    expirar_pagamento(pagamento_id)
    return _do_usuario(uid, pagamento_id)


def status(uid, pagamento_id):
    pag = obter(uid, pagamento_id)
    restante = max(0, int(pag["expira_em"] - time.time())) if pag["status"] == "pendente" and pag["expira_em"] else 0
    return {"status": pag["status"], "restante_segundos": restante, "pedido_id": pag["pedido_id"]}


def processar_webhook(corpo, assinatura):
    """Notificação do gateway: verifica a origem, ignora duplicatas e só então confirma (7.5/7.7)."""
    if not stripe.verificar_assinatura(corpo, assinatura):
        raise NaoAutenticado("Assinatura inválida.")
    try:
        ev = json.loads(corpo)
        id_ev, tipo, ref = ev["id"], ev["type"], ev["referencia"]
    except (ValueError, KeyError, TypeError):
        raise DadosInvalidos("Evento malformado.")
    if not repo.registrar_evento(id_ev):
        return {"resultado": "duplicado"}
    pag = repo.obter_por_referencia(ref)
    if not pag or pag["status"] != "pendente":
        return {"resultado": "ignorado"}
    if tipo == "payment.succeeded":
        if pag["forma"] == "pix" and pag["expira_em"] <= time.time():
            _devolver_ao_carrinho(pag, "expirado")
            return {"resultado": "expirado"}
        return {"resultado": _aprovar(pag) or "ignorado"}
    if tipo == "payment.failed":
        _devolver_ao_carrinho(pag, "recusado")
        return {"resultado": "recusado"}
    return {"resultado": "ignorado"}


def simular_pagamento_pix(uid, pagamento_id):
    """Demonstração: faz o papel do banco/Stripe confirmando o PIX por um webhook assinado."""
    pag = obter(uid, pagamento_id)
    corpo, assinatura = stripe.montar_evento("payment.succeeded", pag["referencia_stripe"])
    return processar_webhook(corpo, assinatura)
