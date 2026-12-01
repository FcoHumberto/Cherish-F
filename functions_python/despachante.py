"""Simula o disparo de Azure Functions por eventos (estilo orientado a eventos, ADR-004).

Em produção, o sistema publicaria o evento no Azure e a função (Python) seria executada
fora dos containers Nomad. Aqui o despacho é feito em uma thread (ou de forma síncrona nos testes).
"""
import logging
import threading

from backend import config

log = logging.getLogger("cherish.eventos")


def _executar(handler, payload, encerrar_conexao=False):
    try:
        handler(payload)
    except Exception:  # uma função com defeito nunca derruba a compra
        log.exception("falha na função orientada a eventos %s", getattr(handler, "__name__", "?"))
    finally:
        if encerrar_conexao:  # a thread acaba aqui: devolve a conexão ao PostgreSQL
            from backend.acesso_dados import banco
            banco.fechar_conexoes()


def publicar(evento, payload):
    from functions_python import funcoes  # importação tardia evita ciclo com a camada de negócio
    handler = funcoes.HANDLERS[evento]
    if config.EVENTOS_SINCRONOS:
        _executar(handler, payload)
    else:
        threading.Thread(target=_executar, args=(handler, payload, True), daemon=True).start()
