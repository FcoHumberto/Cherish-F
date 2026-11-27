"""Infraestrutura da camada de Apresentação: sessão, CSRF, filtros, decoradores e erros."""
import hmac
import json
import secrets
from datetime import datetime
from functools import wraps

from flask import abort, flash, g, jsonify, redirect, render_template, request, session, url_for
from markupsafe import Markup

from backend.apresentacao import imagens
from backend.negocio import acessibilidade, contas, notificacoes, pedidos, validacoes
from backend.negocio.erros import ErroNegocio

ENDPOINT_WEBHOOK = "/api/v1/pagamentos/webhook"


def eh_api():
    return request.path.startswith("/api/")


def token_csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def resposta_erro(status, mensagem, campos=None):
    if eh_api():
        return jsonify({"erro": mensagem, "campos": campos or {}}), status
    return render_template("erro.html", status=status, mensagem=mensagem), status


def exige_login(f):
    @wraps(f)
    def interno(*a, **kw):
        if not g.usuario:
            if eh_api():
                return resposta_erro(401, "Autenticação necessária.")
            return redirect(url_for("web.login", next=request.full_path.rstrip("?")))  # RF38
        return f(*a, **kw)
    return interno


def exige_vendedor(f):
    @wraps(f)
    @exige_login
    def interno(*a, **kw):
        if g.usuario["tipo"] != "vendedor":
            return resposta_erro(403, "Área exclusiva para vendedores.")
        return f(*a, **kw)
    return interno


def destino_seguro(destino, padrao):
    return destino if destino and destino.startswith("/") and not destino.startswith("//") else padrao


def abrir_sessao(token):
    csrf = session.get("csrf")
    session.clear()  # evita fixação de sessão
    session["token"] = token
    session["csrf"] = csrf or secrets.token_hex(16)


def imagem_url(obj, n=0):
    imgs = obj.get("imagens")
    if imgs is None:
        imgs = json.loads(obj.get("imagens_json") or "[]")
    pid = obj.get("produto_id") or obj["id"]
    if n < len(imgs):
        return url_for("web.midia", nome=imgs[n])
    return url_for("web.placeholder", pid=pid, n=n)


def iniciar(app):
    @app.before_request
    def _autenticar():
        g.usuario, g.prefs, g.via_bearer = None, None, False
        cab = request.headers.get("Authorization", "")
        token = session.get("token")
        if cab.startswith("Bearer "):
            token, g.via_bearer = cab[7:], True
        if token:
            g.usuario = contas.autenticar_token(token)  # Auth0 valida a cada requisição
            if not g.usuario and not g.via_bearer:
                session.pop("token", None)
        if g.usuario:
            g.prefs = contas.obter_preferencias(g.usuario["id"])
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and not g.via_bearer and request.path != ENDPOINT_WEBHOOK:
            if eh_api() and not session.get("token"):
                return None
            enviado = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token") or ""
            esperado = session.get("csrf", "")
            if not esperado or not hmac.compare_digest(enviado, esperado):
                return resposta_erro(400, "Sessão expirada ou formulário inválido. Recarregue a página.")

    @app.context_processor
    def _contexto():
        prefs = g.prefs or contas.PADRAO_PREFS
        uid = g.usuario["id"] if g.usuario else None
        return {
            "usuario": g.usuario, "prefs": prefs, "css_usuario": Markup(acessibilidade.css_variaveis(prefs)),
            "carrinho_qtd": pedidos.contar_carrinho(uid) if uid else 0,  # RF18/RF34
            "nao_lidas": notificacoes.contar_nao_lidas(uid) if uid and g.usuario["tipo"] == "vendedor" else 0,
            "csrf": lambda: Markup(f'<input type="hidden" name="csrf_token" value="{token_csrf()}">'),
            "csrf_valor": token_csrf,
            "modo_demo": app.config.get("MODO_DEMO", False),
        }

    app.jinja_env.globals["imagem_url"] = imagem_url

    @app.template_filter("brl")
    def _brl(v):
        return validacoes.brl(v)

    @app.template_filter("data_br")
    def _data(v):
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(v, fmt).strftime("%d/%m/%Y %H:%M")
            except (TypeError, ValueError):
                continue
        return v or ""

    @app.template_filter("estrelas")
    def _estrelas(nota):
        n = int(round(nota or 0))
        return "★" * n + "☆" * (5 - n)

    @app.errorhandler(ErroNegocio)
    def _erro_negocio(e):
        return resposta_erro(e.status, e.mensagem, e.campos)

    for codigo, texto in ((404, "Página não encontrada."), (413, "Arquivo muito grande."), (405, "Método não permitido.")):
        app.register_error_handler(codigo, lambda e, c=codigo, t=texto: resposta_erro(c, t))

    @app.after_request
    def _cabecalhos(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        return resp
