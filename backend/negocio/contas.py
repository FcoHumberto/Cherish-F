"""Contas: cadastro, login, perfil, configurações e preferências (CMP02)."""
import hashlib
import hmac
import secrets
import time

from backend.acesso_dados import armazenamento_arquivos, banco
from backend.acesso_dados import repositorio_preferencias as prefs_repo
from backend.acesso_dados import repositorio_usuarios as repo
from backend.integracoes import auth0_adapter as auth0
from backend.integracoes import vault_adapter as vault
from backend.negocio import acessibilidade, notificacoes, validacoes
from backend.negocio.erros import Conflito, DadosInvalidos, NaoAutenticado, NaoEncontrado

PADRAO_PREFS = {
    "exibir_nome_comentarios": True, "dois_fatores": False, "recomendacoes_historico": True,
    "tamanho_fonte": "medio", "produtos_por_vez": 12,
    "cores_botoes": {"preset": "padrao", **{k: acessibilidade.PRESETS["padrao"][k] for k in ("avancar", "voltar")}},
}


def publico(u):
    return {"id": u["id"], "nome": u["nome"], "email": u["email"], "tipo": u["tipo"],
            "telefone": validacoes.formatar_telefone(u["telefone"]), "endereco_padrao": u["endereco_padrao"],
            "foto": u["foto"]}


def _validar_dados(nome, email, telefone, tipo):
    erros = {}
    if len((nome or "").strip()) < 2:
        erros["nome"] = "Informe o nome de usuário."
    if not validacoes.email_valido((email or "").strip()):
        erros["email"] = "Informe um e-mail válido."
    tel = validacoes.normalizar_telefone(telefone)
    if not tel:
        erros["telefone"] = "Use o formato +XX (XX) XXXXX-XXXX."
    if tipo not in ("comum", "vendedor"):
        erros["tipo"] = "Escolha o tipo de usuário."
    return erros, tel


def cadastrar(nome, email, telefone, tipo, senha, endereco=None):
    erros, tel = _validar_dados(nome, email, telefone, tipo)
    if not validacoes.senha_forte(senha):
        erros["senha"] = "A senha precisa ter 8+ caracteres, com letras e números."
    if erros:
        raise DadosInvalidos("Verifique os campos informados.", erros)
    try:
        uid = repo.criar(nome.strip(), email.strip().lower(), tel, tipo, (endereco or "").strip())
    except banco.IntegridadeViolada:
        raise Conflito("Este e-mail já está cadastrado.", {"email": "E-mail já cadastrado."})  # RN01
    auth0.registrar_credencial(uid, senha)
    prefs_repo.salvar(uid, PADRAO_PREFS)
    return publico(repo.obter(uid))


# ---------- preferências ----------
def obter_preferencias(uid):
    salvas = prefs_repo.obter(uid) or {}
    return {**PADRAO_PREFS, **salvas}


def salvar_configuracoes(uid, exibir_nome, dois_fatores, recomendacoes):
    p = obter_preferencias(uid)
    p.update(exibir_nome_comentarios=bool(exibir_nome), dois_fatores=bool(dois_fatores),
             recomendacoes_historico=bool(recomendacoes))
    prefs_repo.salvar(uid, p)
    return p


def salvar_acessibilidade(uid, tamanho_fonte, produtos_por_vez, preset, avancar=None, voltar=None):
    p = obter_preferencias(uid)
    cores = acessibilidade.cores_validas(preset, avancar, voltar)
    try:
        por_vez = int(produtos_por_vez)
    except (TypeError, ValueError):
        por_vez = 0
    if tamanho_fonte not in acessibilidade.TAMANHOS_FONTE or por_vez not in acessibilidade.PRODUTOS_POR_VEZ or not cores:
        raise DadosInvalidos("Opções de acessibilidade inválidas. Use códigos HEX no formato #RRGGBB.")
    p.update(tamanho_fonte=tamanho_fonte, produtos_por_vez=por_vez, cores_botoes=cores)
    prefs_repo.salvar(uid, p)
    return p


# ---------- login / sessão ----------
def _hash_codigo(codigo):
    return hmac.new(vault.obter_segredo("auth0_jwt").encode(), codigo.encode(), hashlib.sha256).hexdigest()


_falhas = {}  # e-mail -> (tentativas, bloqueado_ate); em produção isso fica no Auth0
MAX_TENTATIVAS, BLOQUEIO_S = 5, 300


def entrar(email, senha):
    chave = (email or "").strip().lower()
    tentativas, ate = _falhas.get(chave, (0, 0))
    if ate > time.time():
        raise NaoAutenticado("Muitas tentativas. Aguarde alguns minutos e tente novamente.")
    u = repo.obter_por_email(chave)
    if not u or u["status"] != "ativo" or not auth0.verificar_credencial(u["id"], senha or ""):
        tentativas += 1
        _falhas[chave] = (tentativas, time.time() + BLOQUEIO_S if tentativas >= MAX_TENTATIVAS else 0)
        raise NaoAutenticado("E-mail ou senha incorretos.")
    _falhas.pop(chave, None)
    prefs = obter_preferencias(u["id"])
    if prefs["dois_fatores"]:
        codigo = f"{secrets.randbelow(10 ** 6):06d}"
        desafio = auth0.assinar({"uid": u["id"], "h": _hash_codigo(codigo)}, "2fa", 5)
        notificacoes.enviar_codigo_2fa(u, codigo)
        return {"requer_2fa": True, "desafio": desafio, "usuario": publico(u)}
    return {"requer_2fa": False, "token": auth0.emitir_token(u["id"], u["tipo"]), "usuario": publico(u),
            "sugerir_2fa": True}  # RF04


def validar_2fa(desafio, codigo):
    d = auth0.verificar(desafio, "2fa")
    if not d or not hmac.compare_digest(d["h"], _hash_codigo((codigo or "").strip())):
        raise NaoAutenticado("Código inválido ou expirado.")
    u = repo.obter(d["uid"])
    return {"token": auth0.emitir_token(u["id"], u["tipo"]), "usuario": publico(u)}


def autenticar_token(token):
    """Validação do token a cada requisição (Auth0) antes das regras de negócio."""
    d = auth0.validar_token(token)
    if not d:
        return None
    u = repo.obter(int(d["sub"]))
    return publico(u) if u and u["status"] == "ativo" else None


# ---------- senha ----------
def esqueci_senha(email, url_base):
    """Sempre responde igual, exista o e-mail ou não (evita enumeração de contas)."""
    u = repo.obter_por_email((email or "").strip().lower())
    if u and u["status"] == "ativo":
        token = auth0.assinar({"uid": u["id"], "s": auth0.selo_credencial(u["id"])}, "reset", 30)
        notificacoes.enviar_link_redefinicao(u["email"], u["nome"], f"{url_base}/redefinir-senha/{token}")


def _dados_reset(token):
    d = auth0.verificar(token, "reset")
    if not d or d["s"] != auth0.selo_credencial(d["uid"]):
        raise DadosInvalidos("Link inválido ou expirado. Solicite um novo.")
    return d


def validar_link_redefinicao(token):
    _dados_reset(token)


def redefinir_senha(token, nova):
    d = _dados_reset(token)
    if not validacoes.senha_forte(nova):
        raise DadosInvalidos("A senha precisa ter 8+ caracteres, com letras e números.", {"senha": "Senha fraca."})
    auth0.alterar_senha(d["uid"], nova)


# ---------- perfil ----------
def obter(uid):
    u = repo.obter(uid)
    if not u:
        raise NaoEncontrado("Usuário não encontrado.")
    return publico(u)


def editar(uid, dados, confirmado, nova_senha=None, foto_bytes=None):
    """RF05/RF07/RN03: alteração só é aplicada após confirmação explícita."""
    if not confirmado:
        raise DadosInvalidos("Confirme a alteração para aplicá-la.")
    atual = repo.obter(uid)
    nome = dados.get("nome", atual["nome"])
    email = (dados.get("email", atual["email"]) or "").strip().lower()
    telefone = dados.get("telefone", atual["telefone"])
    tipo = dados.get("tipo", atual["tipo"])
    erros, tel = _validar_dados(nome, email, telefone, tipo)
    if nova_senha and not validacoes.senha_forte(nova_senha):
        erros["nova_senha"] = "A senha precisa ter 8+ caracteres, com letras e números."
    foto = None
    if foto_bytes:
        foto = armazenamento_arquivos.salvar_imagem(foto_bytes)
        if not foto:
            erros["foto"] = "Envie uma imagem PNG, JPG, GIF ou WEBP de até 3 MB."
    if erros:
        raise DadosInvalidos("Verifique os campos informados.", erros)
    campos = {"nome": nome.strip(), "email": email, "telefone": tel, "tipo": tipo,
              "endereco_padrao": (dados.get("endereco_padrao", atual["endereco_padrao"]) or "").strip()}
    if foto:
        campos["foto"] = foto
    try:
        repo.atualizar(uid, **campos)
    except banco.IntegridadeViolada:
        raise Conflito("Este e-mail já está em uso.", {"email": "E-mail já cadastrado."})
    if nova_senha:
        auth0.alterar_senha(uid, nova_senha)
    return publico(repo.obter(uid))


def excluir(uid, confirmado):
    if not confirmado:
        raise DadosInvalidos("Confirme a exclusão da conta.")
    repo.anonimizar(uid)
    auth0.remover_credencial(uid)
