"""Produtos e estoque (CMP03): cadastro com comprovação de posse, listagem, detalhe e avaliações."""
from decimal import Decimal, InvalidOperation

from backend import config
from backend.acesso_dados import armazenamento_arquivos, banco
from backend.acesso_dados import repositorio_avaliacoes as aval_repo
from backend.acesso_dados import repositorio_pedidos as pedidos_repo
from backend.acesso_dados import repositorio_produtos as repo
from backend.negocio import contas
from backend.negocio.erros import Conflito, DadosInvalidos, NaoEncontrado, SemPermissao


def preco_final(p):
    return (p["preco_centavos"] * (100 - p["promocao_percentual"]) + 50) // 100


def _decorar(p):
    p["preco_final"] = preco_final(p)
    p["em_promocao"] = p["promocao_percentual"] > 0
    p["resumo"] = p["descricao"][:90] + ("…" if len(p["descricao"]) > 90 else "")
    return p


def centavos(texto):
    t = str(texto or "").replace("R$", "").replace(" ", "")
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    try:
        v = Decimal(t)
    except InvalidOperation:
        return None
    return int(v * 100) if v > 0 else None


def listar(q="", categoria="", pagina=1, por_pagina=12):
    pagina = max(1, pagina)
    itens, total = repo.listar((q or "").strip(), categoria or "", por_pagina, (pagina - 1) * por_pagina)
    return {"itens": [_decorar(i) for i in itens], "total": total, "pagina": pagina,
            "paginas": max(1, -(-total // por_pagina))}


def detalhe(pid, usuario=None):
    p = repo.obter(pid)
    dono = bool(usuario) and p and usuario["id"] == p["vendedor_id"]
    if not p or (p["status"] != "ativo" and not dono):
        raise NaoEncontrado("Produto não encontrado.")
    _decorar(p)
    avs = aval_repo.listar(pid)
    for a in avs:
        a["autor_exibido"] = a["autor"] if a["exibir_nome"] else "Usuário anônimo"  # RF29
    p["avaliacoes"] = avs
    p["eh_dono"] = dono
    p["pode_avaliar"] = bool(usuario) and not dono and pedidos_repo.entregues_do_usuario(usuario["id"], pid) > 0 \
        and not aval_repo.existe(pid, usuario["id"])
    return p


def _validar(dados, parcial=False):
    erros = {}
    nome = (dados.get("nome") or "").strip()
    desc = (dados.get("descricao") or "").strip()
    preco = centavos(dados.get("preco"))
    try:
        estoque = int(dados.get("estoque"))
    except (TypeError, ValueError):
        estoque = -1
    try:
        promo = int(dados.get("promocao") or 0)
    except ValueError:
        promo = -1
    cat = dados.get("categoria") or "Outros"
    if len(nome) < 3:
        erros["nome"] = "Informe o nome do produto."
    if len(desc) < 10:
        erros["descricao"] = "Descreva o produto (mín. 10 caracteres)."
    if not preco:
        erros["preco"] = "Informe um preço válido."
    if estoque < 0:
        erros["estoque"] = "Informe a quantidade em estoque."
    if not 0 <= promo <= 90:
        erros["promocao"] = "O desconto deve ficar entre 0% e 90%."
    if cat not in config.CATEGORIAS:
        erros["categoria"] = "Categoria inválida."
    return erros, dict(nome=nome, descricao=desc, categoria=cat, preco_centavos=preco,
                       promocao_percentual=promo, estoque=estoque)


def _salvar_imagens(arquivos):
    nomes = []
    for dados in arquivos[:config.MAX_IMAGENS_PRODUTO]:
        if dados:
            n = armazenamento_arquivos.salvar_imagem(dados)
            if not n:
                raise DadosInvalidos("Imagem inválida.", {"imagens": "Use PNG, JPG, GIF ou WEBP de até 3 MB."})
            nomes.append(n)
    return nomes


def cadastrar(usuario, dados, comprovante_tipo, comprovante_ref, imagens=()):
    """RF11: apenas vendedor com comprovação de posse cadastra produto."""
    if usuario["tipo"] != "vendedor":
        raise SemPermissao("Apenas vendedores podem cadastrar produtos.")
    erros, campos = _validar(dados)
    if comprovante_tipo not in config.TIPOS_COMPROVANTE:
        erros["comprovante_tipo"] = "Selecione o tipo de comprovante."
    if len((comprovante_ref or "").strip()) < 4:
        erros["comprovante_ref"] = "Informe o número/chave do comprovante."
    if erros:
        raise DadosInvalidos("Verifique os campos informados.", erros)
    pid = repo.criar(usuario["id"], campos["nome"], campos["descricao"], campos["categoria"],
                     campos["preco_centavos"], campos["promocao_percentual"], campos["estoque"], _salvar_imagens(imagens))
    repo.adicionar_comprovante(pid, comprovante_tipo, comprovante_ref.strip())
    return pid


def _produto_do_vendedor(usuario, pid):
    p = repo.obter(pid)
    if not p:
        raise NaoEncontrado("Produto não encontrado.")
    if p["vendedor_id"] != usuario["id"]:
        raise SemPermissao("Você só pode alterar os seus próprios produtos.")
    return p


def editar(usuario, pid, dados, novas_imagens=(), remover_imagens=()):
    p = _produto_do_vendedor(usuario, pid)
    erros, campos = _validar(dados)
    if erros:
        raise DadosInvalidos("Verifique os campos informados.", erros)
    imagens = [i for i in p["imagens"] if i not in remover_imagens] + _salvar_imagens(novas_imagens)
    campos["imagens"] = imagens[:config.MAX_IMAGENS_PRODUTO]
    campos["status"] = "ativo" if dados.get("ativo", "1") == "1" else "inativo"
    repo.atualizar(pid, **campos)


def meus_produtos(usuario):
    if usuario["tipo"] != "vendedor":
        raise SemPermissao("Área exclusiva para vendedores.")
    itens = repo.listar_por_vendedor(usuario["id"])
    for i in itens:
        _decorar(i)
        i["pendentes"] = repo.contar_pendentes(i["id"])
    return itens


def pedidos_do_produto(usuario, pid):
    _produto_do_vendedor(usuario, pid)
    return pedidos_repo.itens_do_produto(pid)


def avaliar(usuario, pid, nota, comentario):
    if not pedidos_repo.entregues_do_usuario(usuario["id"], pid):
        raise SemPermissao("Só é possível avaliar produtos já entregues a você.")
    try:
        nota = int(nota)
    except (TypeError, ValueError):
        nota = 0
    if not 1 <= nota <= 5:
        raise DadosInvalidos("Escolha de 1 a 5 estrelas.")
    if aval_repo.existe(pid, usuario["id"]):
        raise Conflito("Você já avaliou este produto.")
    exibir = contas.obter_preferencias(usuario["id"])["exibir_nome_comentarios"]
    try:
        aval_repo.criar(pid, usuario["id"], nota, (comentario or "").strip()[:600], exibir)
    except banco.IntegridadeViolada:
        raise Conflito("Você já avaliou este produto.")
