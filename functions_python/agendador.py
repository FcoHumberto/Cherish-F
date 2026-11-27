"""Temporizador que dispara a expiração de PIX vencidos (equivalente a um Timer Trigger)."""
import logging
import threading
import time

from backend.negocio import pagamentos

log = logging.getLogger("cherish.agendador")
_iniciado = False


def _loop(intervalo):
    while True:
        try:
            pagamentos.expirar_pendentes()
        except Exception:
            log.exception("falha ao expirar PIX")
        time.sleep(intervalo)


def iniciar(intervalo=5):
    global _iniciado
    if not _iniciado:
        _iniciado = True
        threading.Thread(target=_loop, args=(intervalo,), daemon=True, name="agendador-pix").start()
