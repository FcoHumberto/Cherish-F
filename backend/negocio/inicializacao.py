"""Preparação do sistema (migrações, dados de demonstração e agendador)."""
from backend import config
from backend.acesso_dados import banco


def preparar():
    banco.migrar()
    from backend.integracoes import auth0_adapter
    auth0_adapter.importar_legado()  # só age em bancos SQLite antigos que ainda têm o arquivo legado
    if config.AGENDADOR_ATIVO:
        from functions_python import agendador
        agendador.iniciar()


def segredo_sessao():
    from backend.integracoes import vault_adapter
    return vault_adapter.obter_segredo("flask")
