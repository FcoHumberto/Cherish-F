"""Adaptador do Postmark (SIMULADO): grava os e-mails em um arquivo JSON Lines.

Falhas aqui nunca devem bloquear operações críticas de compra (7.1).
"""
import json
import logging
import threading
from datetime import datetime

from backend import config

_trava = threading.Lock()
log = logging.getLogger("cherish.postmark")


def enviar(destinatario, assunto, corpo):
    registro = {"data": datetime.now().isoformat(timespec="seconds"), "para": destinatario,
                "assunto": assunto, "corpo": corpo}
    try:
        with _trava, open(config.caminho("postmark_simulado.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")
        log.info("e-mail simulado enviado: %s", assunto)  # sem dados pessoais no log
        return True
    except OSError:
        log.exception("falha ao registrar e-mail simulado")
        return False


def listar(destinatario=None, limite=50):
    arq = config.caminho("postmark_simulado.jsonl")
    if not arq.exists():
        return []
    with _trava:
        linhas = arq.read_text(encoding="utf-8").splitlines()
    itens = [json.loads(l) for l in linhas if l.strip()]
    if destinatario:
        itens = [i for i in itens if i["para"].lower() == destinatario.lower()]
    return list(reversed(itens))[:limite]
