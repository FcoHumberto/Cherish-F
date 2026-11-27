"""Armazenamento de imagens enviadas (foto de perfil e fotos de produtos)."""
import secrets

from backend import config

_ASSINATURAS = [(b"\x89PNG\r\n\x1a\n", "png"), (b"\xff\xd8\xff", "jpg"), (b"GIF8", "gif")]


def _extensao(dados):
    for ass, ext in _ASSINATURAS:
        if dados.startswith(ass):
            return ext
    if dados[:4] == b"RIFF" and dados[8:12] == b"WEBP":
        return "webp"
    return None


def salvar_imagem(dados):
    """Valida pelo conteúdo (não pelo nome) e devolve o nome salvo, ou None se inválida."""
    if not dados or len(dados) > config.MAX_IMAGEM_BYTES:
        return None
    ext = _extensao(dados)
    if not ext:
        return None
    nome = f"{secrets.token_hex(12)}.{ext}"
    pasta = config.caminho("uploads")
    pasta.mkdir(exist_ok=True)
    (pasta / nome).write_bytes(dados)
    return nome


def pasta_uploads():
    p = config.caminho("uploads")
    p.mkdir(exist_ok=True)
    return p
