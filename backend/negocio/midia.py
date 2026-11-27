"""Acesso à pasta de imagens enviadas (a Apresentação não toca o disco de dados diretamente)."""
from backend.acesso_dados import armazenamento_arquivos


def pasta():
    return armazenamento_arquivos.pasta_uploads()
