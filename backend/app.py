"""Fábrica da aplicação Flask (raiz de composição)."""
from flask import Flask

from backend import config
from backend.apresentacao import comum, rotas_api, rotas_web
from backend.negocio import inicializacao


def criar_app():
    inicializacao.preparar()
    app = Flask(__name__, template_folder="apresentacao/templates", static_folder="apresentacao/static")
    app.secret_key = inicializacao.segredo_sessao()
    app.config.update(MAX_CONTENT_LENGTH=16 * 1024 * 1024, SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=config.EM_PRODUCAO,
                      MODO_DEMO=config.MODO_DEMO, JSON_AS_ASCII=False)
    if config.EM_PRODUCAO:  # atrás do proxy HTTPS do Render: usa o protocolo/host reais nos links
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    comum.iniciar(app)
    app.register_blueprint(rotas_web.web)
    app.register_blueprint(rotas_api.api, url_prefix="/api/v1")
    return app
