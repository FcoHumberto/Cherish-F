from backend.acesso_dados import banco
from backend.integracoes import vault_adapter as vault


def obter(uid):
    l = banco.um("SELECT dados_cif FROM preferencias_usuario WHERE usuario_id=?", (uid,))
    return vault.decifrar_json(l["dados_cif"]) if l else None


def salvar(uid, dados):
    banco.executar("INSERT INTO preferencias_usuario (usuario_id, dados_cif) VALUES (?,?) "
                   "ON CONFLICT(usuario_id) DO UPDATE SET dados_cif=excluded.dados_cif",
                   (uid, vault.cifrar_json(dados)))
