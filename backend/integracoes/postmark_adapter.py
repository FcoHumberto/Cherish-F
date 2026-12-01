"""Adaptador do Postmark (SIMULADO): grava os e-mails na tabela `emails_enviados`.

Falhas aqui nunca devem bloquear operações críticas de compra (7.1). Para enviar e-mails de verdade,
troque o corpo de `enviar` por uma chamada à API do Postmark (o token já fica no Vault).
"""
import logging

from backend.acesso_dados import banco

log = logging.getLogger("cherish.postmark")


def enviar(destinatario, assunto, corpo):
    try:
        banco.executar("INSERT INTO emails_enviados (para, assunto, corpo) VALUES (?, ?, ?)",
                       (destinatario, assunto, corpo))
        log.info("e-mail simulado registrado: %s", assunto)  # sem dados pessoais no log
        return True
    except Exception:
        log.exception("falha ao registrar e-mail simulado")
        return False


def listar(destinatario=None, limite=50):
    if destinatario:
        linhas = banco.todos("SELECT data, para, assunto, corpo FROM emails_enviados WHERE lower(para) = lower(?) "
                             "ORDER BY id DESC LIMIT ?", (destinatario, limite))
    else:
        linhas = banco.todos("SELECT data, para, assunto, corpo FROM emails_enviados ORDER BY id DESC LIMIT ?", (limite,))
    return linhas
