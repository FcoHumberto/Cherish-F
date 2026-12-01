"""Acesso às imagens enviadas (a Apresentação não toca o banco diretamente)."""
from backend.acesso_dados import armazenamento_arquivos


def obter(nome):
    return armazenamento_arquivos.obter(nome)
