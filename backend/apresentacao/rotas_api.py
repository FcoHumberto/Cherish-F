"""API REST /api/v1 (catálogo 7.2). Mesmos serviços de negócio das páginas web."""
import re

from flask import Blueprint, g, jsonify, request

from backend.apresentacao.comum import exige_login, exige_vendedor, resposta_erro
from backend.negocio import contas, enderecos, pagamentos, pedidos, produtos
from backend.negocio.erros import DadosInvalidos

api = Blueprint("api", __name__)


def _json():
    return request.get_json(silent=True) or {}


def _id(valor):
    if not re.fullmatch(r"\d+", valor):
        raise DadosInvalidos("Identificador inválido.")
    return int(valor)


@api.errorhandler(DadosInvalidos)
def _invalido(e):
    return resposta_erro(400 if e.mensagem == "Identificador inválido." else 422, e.mensagem, e.campos)


@api.route("/auth/login", methods=["POST"])
def login():
    d = _json()
    r = contas.entrar(d.get("email"), d.get("senha"))
    if r["requer_2fa"]:
        return jsonify({"requer_2fa": True, "desafio": r["desafio"]})
    return jsonify({"token": r["token"], "usuario": r["usuario"]})


@api.route("/usuarios", methods=["POST"])
def criar_usuario():
    d = _json()
    u = contas.cadastrar(d.get("nome"), d.get("email"), d.get("telefone"), d.get("tipo"), d.get("senha"), d.get("endereco"))
    return jsonify(u), 201


@api.route("/produtos")
def listar_produtos():
    try:
        pagina = int(request.args.get("pagina", 1))
        por = int(request.args.get("por_pagina", 12))
    except ValueError:
        return resposta_erro(400, "Parâmetros de paginação inválidos.")
    if pagina < 1 or not 1 <= por <= 100:
        return resposta_erro(400, "Parâmetros de paginação inválidos.")
    return jsonify(produtos.listar(request.args.get("q", ""), request.args.get("categoria", ""), pagina, por))


@api.route("/produtos/<pid>")
def detalhar_produto(pid):
    p = produtos.detalhe(_id(pid), g.usuario)
    return jsonify({"id": p["id"], "nome": p["nome"], "loja": p["loja"], "preco": p["preco_final"] / 100,
                    "promocao": p["em_promocao"], "estoque": p["estoque"], "descricao": p["descricao"],
                    "nota_media": p["nota_media"]})


@api.route("/produtos", methods=["POST"])
@exige_vendedor
def cadastrar_produto():
    d = _json()
    pid = produtos.cadastrar(g.usuario, d, d.get("comprovante_tipo"), d.get("comprovante_ref"))
    return jsonify({"id": pid}), 201


@api.route("/carrinho/itens", methods=["POST"])
@exige_login
def adicionar_item():
    d = _json()
    pedidos.adicionar_ao_carrinho(g.usuario, d.get("produto_id"), d.get("quantidade", 1))
    return jsonify({"ok": True}), 201


@api.route("/pedidos", methods=["POST"])
@exige_login
def confirmar_compra():
    d = _json()
    pag = pagamentos.iniciar(g.usuario, d.get("forma"), d.get("endereco"), d.get("cpf"), d.get("cartao"))
    return jsonify({"pagamento_id": pag["id"], "status": pag["status"], "pedido_id": pag["pedido_id"],
                    "pix_codigo": pag["pix_codigo"], "expira_em": pag["expira_em"]}), 201


@api.route("/pagamentos/webhook", methods=["POST"])
def webhook():
    return jsonify(pagamentos.processar_webhook(request.get_data(), request.headers.get("Stripe-Signature")))


@api.route("/pagamentos/<pid>/status")
@exige_login
def status_pagamento(pid):
    return jsonify(pagamentos.status(g.usuario["id"], _id(pid)))


@api.route("/pedidos/<pid>/reembolso", methods=["POST"])
@exige_login
def reembolso(pid):
    return jsonify(pedidos.solicitar_reembolso(g.usuario["id"], _id(pid)))


@api.route("/enderecos/sugestoes")
def sugestoes():
    return jsonify(enderecos.sugerir(request.args.get("q", "")))
