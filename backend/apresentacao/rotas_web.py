"""Controladores das páginas web. Só falam com a camada de Negócio."""
from flask import Blueprint, current_app, flash, g, redirect, render_template, request, session, url_for

from backend import config
from backend.apresentacao import imagens
from backend.apresentacao.comum import (abrir_sessao, destino_seguro, exige_login, exige_vendedor, resposta_erro)
from backend.negocio import (acessibilidade, contas, midia, notificacoes, pagamentos, pedidos, produtos,
                             recomendacoes)
from backend.negocio.erros import ErroNegocio

web = Blueprint("web", __name__)


def _flash_erro(e):
    flash(e.mensagem, "erro")


# ======================= autenticação e conta =======================
@web.route("/login", methods=["GET", "POST"])
def login():
    if g.usuario:
        return redirect(url_for("web.produtos"))
    proximo = request.values.get("next", "")
    if request.method == "POST":
        try:
            r = contas.entrar(request.form.get("email"), request.form.get("senha"))
        except ErroNegocio as e:
            _flash_erro(e)
            return render_template("login.html", email=request.form.get("email", ""), proximo=proximo), e.status
        if r["requer_2fa"]:
            session["desafio_2fa"], session["proximo"] = r["desafio"], proximo
            return redirect(url_for("web.verificar_2fa"))
        abrir_sessao(r["token"])
        if r.get("sugerir_2fa"):  # RF04
            flash("Dica de segurança: ative a verificação de dois fatores em Perfil › Configurações.", "aviso")
        return redirect(destino_seguro(proximo, url_for("web.produtos")))
    return render_template("login.html", email="", proximo=proximo)


@web.route("/verificar-2fa", methods=["GET", "POST"])
def verificar_2fa():
    if "desafio_2fa" not in session:
        return redirect(url_for("web.login"))
    if request.method == "POST":
        try:
            r = contas.validar_2fa(session["desafio_2fa"], request.form.get("codigo"))
        except ErroNegocio as e:
            _flash_erro(e)
            return render_template("verificar_2fa.html"), e.status
        proximo = session.get("proximo", "")
        abrir_sessao(r["token"])
        return redirect(destino_seguro(proximo, url_for("web.produtos")))
    return render_template("verificar_2fa.html")


@web.route("/cadastro", methods=["GET", "POST"])
def cadastro():
    if request.method == "POST":
        f = request.form
        try:
            contas.cadastrar(f.get("nome"), f.get("email"), f.get("telefone"), f.get("tipo"), f.get("senha"), f.get("endereco"))
        except ErroNegocio as e:
            _flash_erro(e)
            return render_template("cadastro.html", dados=f, erros=e.campos), e.status
        flash("Conta criada com sucesso! Entre para continuar.", "sucesso")
        return redirect(url_for("web.login"))  # RF01.2
    return render_template("cadastro.html", dados={}, erros={})


@web.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("web.produtos"))


@web.route("/esqueci-senha", methods=["GET", "POST"])
def esqueci_senha():
    if request.method == "POST":
        contas.esqueci_senha(request.form.get("email"), request.host_url.rstrip("/"))
        flash("Se o e-mail estiver cadastrado, enviamos um link para criar uma nova senha.", "sucesso")
        return redirect(url_for("web.login"))
    return render_template("esqueci_senha.html")


@web.route("/redefinir-senha/<token>", methods=["GET", "POST"])
def redefinir_senha(token):
    try:
        contas.validar_link_redefinicao(token)
        if request.method == "POST":
            contas.redefinir_senha(token, request.form.get("senha"))
            flash("Senha alterada! Entre com a nova senha.", "sucesso")
            return redirect(url_for("web.login"))
    except ErroNegocio as e:
        _flash_erro(e)
        return render_template("redefinir_senha.html", token=token, invalido=e.status == 422 and request.method == "GET"), e.status
    return render_template("redefinir_senha.html", token=token, invalido=False)


# ======================= catálogo =======================
@web.route("/")
@web.route("/produtos")
def produtos_():
    por_pagina = g.prefs["produtos_por_vez"] if g.prefs else 12  # RF31
    try:
        pagina = int(request.args.get("pagina", 1))
    except ValueError:
        pagina = 1
    q, cat = request.args.get("q", ""), request.args.get("categoria", "")
    lista = produtos.listar(q, cat, pagina, por_pagina)
    recomendados = recomendacoes.recomendar(g.usuario["id"]) if g.usuario and pagina == 1 and not q and not cat else None
    return render_template("produtos.html", lista=lista, q=q, categoria=cat, categorias=config.CATEGORIAS,
                           recomendados=recomendados)


web.add_url_rule("/", endpoint="produtos", view_func=produtos_)  # alias usado em url_for('web.produtos')


@web.route("/produto/<int:pid>")
def produto(pid):
    p = produtos.detalhe(pid, g.usuario)
    if g.usuario and not p["eh_dono"]:
        recomendacoes.registrar_acesso(g.usuario["id"], pid)  # RF26
    voltar = url_for("web.meus_produtos") if request.args.get("de") == "meus" else url_for("web.produtos")
    return render_template("produto.html", p=p, voltar=voltar)


@web.route("/produto/<int:pid>/carrinho", methods=["POST"])
@exige_login
def adicionar_carrinho(pid):
    try:
        pedidos.adicionar_ao_carrinho(g.usuario, pid, request.form.get("quantidade", 1))
        flash("Produto adicionado ao carrinho.", "sucesso")
    except ErroNegocio as e:
        _flash_erro(e)
    return redirect(url_for("web.produto", pid=pid))


@web.route("/produto/<int:pid>/avaliar", methods=["POST"])
@exige_login
def avaliar(pid):
    try:
        produtos.avaliar(g.usuario, pid, request.form.get("nota"), request.form.get("comentario"))
        flash("Obrigado pela sua avaliação!", "sucesso")
    except ErroNegocio as e:
        _flash_erro(e)
    return redirect(url_for("web.produto", pid=pid))


@web.route("/produto/<int:pid>/placeholder/<int:n>.svg")
def placeholder(pid, n):
    p = produtos.detalhe(pid, g.usuario)
    resp = current_app.response_class(imagens.svg_placeholder(p["nome"], p["categoria"], n % 3), mimetype="image/svg+xml")
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp


@web.route("/midia/<nome>")
def midia_(nome):
    arq = midia.obter(nome)
    if not arq:
        return resposta_erro(404, "Imagem não encontrada.")
    resp = current_app.response_class(arq[1], mimetype=arq[0])
    resp.headers["Cache-Control"] = "public, max-age=86400, immutable"  # o nome do arquivo é aleatório e nunca muda
    return resp


web.add_url_rule("/midia/<nome>", endpoint="midia", view_func=midia_)


# ======================= carrinho e compra =======================
@web.route("/carrinho")
@exige_login
def carrinho():
    return render_template("carrinho.html", c=pedidos.listar_carrinho(g.usuario["id"]), voltar=url_for("web.produtos"))


@web.route("/carrinho/remover/<int:item_id>", methods=["POST"])
@exige_login
def remover_item(item_id):
    try:
        pedidos.remover_do_carrinho(g.usuario["id"], item_id)
    except ErroNegocio as e:
        _flash_erro(e)
    return redirect(url_for("web.carrinho"))


@web.route("/compra/entrega", methods=["GET", "POST"])
@exige_login
def entrega():
    if not pedidos.contar_carrinho(g.usuario["id"]):
        return redirect(url_for("web.carrinho"))
    if request.method == "POST":
        endereco = (request.form.get("endereco") or "").strip()
        if len(endereco) < 8:
            flash("Informe o local de entrega.", "erro")
        else:
            session["endereco_entrega"] = endereco
            return redirect(url_for("web.recibo"))
    return render_template("entrega.html", voltar=url_for("web.carrinho"),
                           registrado=g.usuario["endereco_padrao"], atual=session.get("endereco_entrega", ""))


@web.route("/compra/recibo")
@exige_login
def recibo():
    try:
        r = pagamentos.resumo_recibo(g.usuario["id"], session.get("endereco_entrega"))
    except ErroNegocio as e:
        _flash_erro(e)
        return redirect(url_for("web.entrega" if e.status == 422 else "web.carrinho"))
    return render_template("recibo.html", r=r, voltar=url_for("web.entrega"))


@web.route("/compra/pagamento", methods=["GET", "POST"])
@exige_login
def pagamento():
    erros = {}
    if request.method == "POST":
        f = request.form
        cartao = {"numero": f.get("cartao_numero"), "validade": f.get("validade"), "cvv": f.get("cvv"),
                  "nome": f.get("nome_cartao")}
        try:
            pag = pagamentos.iniciar(g.usuario, f.get("forma"), session.get("endereco_entrega"), f.get("cpf"), cartao)
            if pag["forma"] == "pix":
                return redirect(url_for("web.pix", pagamento_id=pag["id"]))
            return redirect(url_for("web.pagamento_concluido", pagamento_id=pag["id"]))
        except ErroNegocio as e:
            _flash_erro(e)
            erros = e.campos  # dados sensíveis não são reenviados ao formulário
    try:
        r = pagamentos.resumo_recibo(g.usuario["id"], session.get("endereco_entrega"))
    except ErroNegocio as e:
        _flash_erro(e)
        return redirect(url_for("web.carrinho"))
    return render_template("pagamento.html", r=r, erros=erros, voltar=url_for("web.recibo"))


@web.route("/compra/pix/<int:pagamento_id>")
@exige_login
def pix(pagamento_id):
    pag = pagamentos.obter(g.usuario["id"], pagamento_id)
    if pag["status"] == "expirado":
        flash("O tempo do PIX acabou. Seus itens voltaram ao carrinho.", "aviso")  # RF21.3
        return redirect(url_for("web.carrinho"))
    if pag["status"] == "aprovado":
        return redirect(url_for("web.pagamento_concluido", pagamento_id=pagamento_id))
    if pag["status"] != "pendente":
        return redirect(url_for("web.carrinho"))
    st = pagamentos.status(g.usuario["id"], pagamento_id)
    return render_template("pix.html", pag=pag, restante=st["restante_segundos"], qr=imagens.qr_simulado_svg(pag["pix_codigo"]))


@web.route("/compra/pix/<int:pagamento_id>/simular", methods=["POST"])
@exige_login
def pix_simular(pagamento_id):
    if not current_app.config["MODO_DEMO"]:
        return resposta_erro(404, "Página não encontrada.")
    pagamentos.simular_pagamento_pix(g.usuario["id"], pagamento_id)
    return redirect(url_for("web.pix", pagamento_id=pagamento_id))


@web.route("/compra/concluido/<int:pagamento_id>")
@exige_login
def pagamento_concluido(pagamento_id):
    pag = pagamentos.obter(g.usuario["id"], pagamento_id)
    if pag["status"] != "aprovado":
        return redirect(url_for("web.carrinho"))
    session.pop("endereco_entrega", None)
    return render_template("pagamento_ok.html", pag=pag)


# ======================= pedidos =======================
@web.route("/meus-pedidos")
@exige_login
def meus_pedidos():
    return render_template("meus_pedidos.html", itens=pedidos.listar_pedidos(g.usuario["id"]))


@web.route("/pedido/<int:item_id>")
@exige_login
def pedido(item_id):
    return render_template("pedido_detalhes.html", i=pedidos.detalhes(g.usuario["id"], item_id), voltar=url_for("web.meus_pedidos"))


@web.route("/pedido/<int:item_id>/reembolso", methods=["POST"])
@exige_login
def reembolso(item_id):
    try:
        pedidos.solicitar_reembolso(g.usuario["id"], item_id)
        flash("Reembolso solicitado. A loja irá analisar o seu pedido.", "sucesso")
    except ErroNegocio as e:
        _flash_erro(e)
    return redirect(url_for("web.pedido", item_id=item_id))


@web.route("/pedido/<int:item_id>/recebido", methods=["POST"])
@exige_login
def recebido(item_id):
    try:
        status = pedidos.confirmar_recebimento(g.usuario["id"], item_id)
        flash("Recebimento confirmado. O pedido foi marcado como 'Entregue'." if status == "Entregue" else
              "Recebimento confirmado. O status muda para 'Entregue' quando o vendedor também confirmar.", "sucesso")
    except ErroNegocio as e:
        _flash_erro(e)
    return redirect(url_for("web.pedido", item_id=item_id))


@web.route("/acessados")
@exige_login
def acessados():
    return render_template("acessados.html", itens=recomendacoes.acessados_recentes(g.usuario["id"]))


# ======================= perfil e configurações =======================
@web.route("/perfil", methods=["GET", "POST"])
@exige_login
def perfil():
    erros, dados = {}, g.usuario
    if request.method == "POST":
        f = request.form
        arq = request.files.get("foto")
        try:
            g.usuario = contas.editar(
                g.usuario["id"], {k: f.get(k) for k in ("nome", "email", "telefone", "tipo", "endereco_padrao")},
                f.get("confirmar") == "1", f.get("nova_senha") or None, arq.read() if arq and arq.filename else None)
            flash("Dados atualizados.", "sucesso")
            return redirect(url_for("web.perfil"))
        except ErroNegocio as e:
            _flash_erro(e)
            erros, dados = e.campos, {**g.usuario, **f.to_dict()}
    return render_template("perfil.html", dados=dados, erros=erros)


@web.route("/perfil/excluir", methods=["POST"])
@exige_login
def excluir_conta():
    try:
        contas.excluir(g.usuario["id"], request.form.get("confirmar") == "1")
    except ErroNegocio as e:
        _flash_erro(e)
        return redirect(url_for("web.perfil"))
    session.clear()
    flash("Sua conta foi excluída.", "sucesso")
    return redirect(url_for("web.produtos"))


@web.route("/configuracoes", methods=["GET", "POST"])
@exige_login
def configuracoes():
    if request.method == "POST":
        f = request.form
        contas.salvar_configuracoes(g.usuario["id"], f.get("exibir_nome") == "on", f.get("dois_fatores") == "on",
                                    f.get("recomendacoes") == "on")
        flash("Configurações salvas.", "sucesso")
        return redirect(url_for("web.configuracoes"))
    return render_template("configuracoes.html", voltar=url_for("web.perfil"))


@web.route("/configuracoes/acessibilidade", methods=["GET", "POST"])
@exige_login
def acessibilidade_():
    if request.method == "POST":
        f = request.form
        try:
            contas.salvar_acessibilidade(g.usuario["id"], f.get("tamanho_fonte"), f.get("produtos_por_vez"),
                                         f.get("preset"), f.get("avancar_hex"), f.get("voltar_hex"))
            flash("Preferências de acessibilidade salvas.", "sucesso")
            return redirect(url_for("web.acessibilidade"))
        except ErroNegocio as e:
            _flash_erro(e)
    return render_template("acessibilidade.html", voltar=url_for("web.configuracoes"), presets=acessibilidade.PRESETS,
                           tamanhos=acessibilidade.TAMANHOS_FONTE, por_vez=acessibilidade.PRODUTOS_POR_VEZ)


web.add_url_rule("/configuracoes/acessibilidade", endpoint="acessibilidade", view_func=acessibilidade_, methods=["GET", "POST"])


# ======================= área do vendedor =======================
@web.route("/meus-produtos")
@exige_vendedor
def meus_produtos():
    return render_template("meus_produtos.html", itens=produtos.meus_produtos(g.usuario))


def _dados_produto(f):
    return {k: f.get(k) for k in ("nome", "descricao", "categoria", "preco", "estoque", "promocao", "ativo")}


@web.route("/meus-produtos/novo", methods=["GET", "POST"])
@exige_vendedor
def produto_novo():
    erros, dados = {}, {}
    if request.method == "POST":
        f = request.form
        try:
            produtos.cadastrar(g.usuario, _dados_produto(f), f.get("comprovante_tipo"), f.get("comprovante_ref"),
                               [a.read() for a in request.files.getlist("imagens") if a and a.filename])
            flash("Produto publicado!", "sucesso")
            return redirect(url_for("web.meus_produtos"))
        except ErroNegocio as e:
            _flash_erro(e)
            erros, dados = e.campos, f
    return render_template("produto_novo.html", erros=erros, dados=dados, categorias=config.CATEGORIAS,
                           tipos=config.TIPOS_COMPROVANTE, voltar=url_for("web.meus_produtos"))


@web.route("/meus-produtos/<int:pid>", methods=["GET", "POST"])
@exige_vendedor
def produto_editar(pid):
    erros = {}
    if request.method == "POST":
        f = request.form
        try:
            produtos.editar(g.usuario, pid, _dados_produto(f),
                            [a.read() for a in request.files.getlist("imagens") if a and a.filename], f.getlist("remover"))
            flash("Produto atualizado.", "sucesso")
            return redirect(url_for("web.produto_editar", pid=pid))
        except ErroNegocio as e:
            _flash_erro(e)
            erros = e.campos
    p = produtos.detalhe(pid, g.usuario)
    if not p["eh_dono"]:
        return resposta_erro(403, "Você só pode alterar os seus próprios produtos.")
    return render_template("produto_editar.html", p=p, pedidos=produtos.pedidos_do_produto(g.usuario, pid), erros=erros,
                           categorias=config.CATEGORIAS, voltar=url_for("web.meus_produtos"))


@web.route("/meus-produtos/entrega/<int:item_id>", methods=["POST"])
@exige_vendedor
def confirmar_entrega(item_id):
    """Botão 'Confirmar entrega' do vendedor (RN05: o pedido só vira 'Entregue' com a confirmação dos dois lados)."""
    try:
        status = pedidos.confirmar_entrega_vendedor(g.usuario["id"], item_id)
        flash("Entrega confirmada. O pedido foi marcado como 'Entregue'." if status == "Entregue" else
              "Entrega confirmada. O status muda para 'Entregue' quando o comprador também confirmar o recebimento.", "sucesso")
    except ErroNegocio as e:
        _flash_erro(e)
    pid = request.form.get("pid", "")
    return redirect(url_for("web.produto_editar", pid=int(pid)) if pid.isdigit() else url_for("web.meus_produtos"))


@web.route("/meus-produtos/reembolso/<int:item_id>", methods=["POST"])
@exige_vendedor
def conceder_reembolso(item_id):
    try:
        pedidos.conceder_reembolso(g.usuario["id"], item_id)
        flash("Reembolso concedido.", "sucesso")
    except ErroNegocio as e:
        _flash_erro(e)
    return redirect(request.referrer or url_for("web.meus_produtos"))


@web.route("/notificacoes")
@exige_vendedor
def notificacoes_():
    return render_template("notificacoes.html", itens=notificacoes.listar(g.usuario["id"]), voltar=url_for("web.meus_produtos"))


web.add_url_rule("/notificacoes", endpoint="notificacoes", view_func=notificacoes_)


# ======================= demonstração (simulações) =======================
def _so_demo():
    return None if current_app.config["MODO_DEMO"] else resposta_erro(404, "Página não encontrada.")


@web.route("/demo/logistica")
@exige_login
def demo_logistica():
    return _so_demo() or render_template("demo_logistica.html", itens=[i for i in pedidos.listar_pedidos(g.usuario["id"])
                                                                        if i["status"] == "Pendente"])


@web.route("/demo/logistica/<int:item_id>/<acao>", methods=["POST"])
@exige_login
def demo_logistica_acao(item_id, acao):
    if not current_app.config["MODO_DEMO"]:
        return resposta_erro(404, "Página não encontrada.")
    try:
        pedidos.simular_logistica(g.usuario["id"], item_id, acao)
    except ErroNegocio as e:
        _flash_erro(e)
    return redirect(url_for("web.demo_logistica"))


@web.route("/demo/emails")
@exige_login
def demo_emails():
    return _so_demo() or render_template("demo_emails.html", emails=notificacoes.emails_do_usuario(g.usuario["email"]))
