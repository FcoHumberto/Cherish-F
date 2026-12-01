"""Armazenamento de imagens enviadas (foto de perfil e fotos de produtos).

As imagens ficam na tabela `arquivos` do banco (o disco do Render é efêmero e seria apagado a cada deploy).
"""
import secrets

from backend import config
from backend.acesso_dados import banco

_ASSINATURAS = [(b"\x89PNG\r\n\x1a\n", "png"), (b"\xff\xd8\xff", "jpg"), (b"GIF8", "gif")]
_MIME = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}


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
    banco.executar("INSERT INTO arquivos (nome, tipo_mime, dados) VALUES (?, ?, ?)", (nome, _MIME[ext], dados))
    return nome


def obter(nome):
    """Devolve (tipo_mime, bytes) ou None. Lê também arquivos legados de dados/uploads."""
    linha = banco.um("SELECT tipo_mime, dados FROM arquivos WHERE nome = ?", (nome,))
    if linha:
        return linha["tipo_mime"], bytes(linha["dados"])
    legado = config.DADOS_DIR / "uploads" / nome
    if "/" not in nome and "\\" not in nome and legado.is_file():
        return _MIME.get(nome.rsplit(".", 1)[-1], "application/octet-stream"), legado.read_bytes()
    return None
