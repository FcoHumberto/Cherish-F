"""Adaptador do Stripe (SIMULADO).

- CPF, número do cartão e chave PIX são usados apenas dentro destas funções para
  "validar" o pagamento e NUNCA são gravados nem registrados em log (RNF03/RN06).
- Cartões de teste: 4242 4242 4242 4242 (aprovado) e 4000 0000 0000 0002 (recusado).
- Notificações (webhook) são assinadas com HMAC e verificadas na origem (7.5).
"""
import hashlib
import hmac
import json
import secrets
import time

from backend import config
from backend.integracoes import vault_adapter as vault

CARTAO_RECUSADO = "4000000000000002"


def _luhn(numero):
    soma, alterna = 0, False
    for d in reversed(numero):
        n = int(d)
        if alterna:
            n = n * 2 - 9 if n * 2 > 9 else n * 2
        soma += n
        alterna = not alterna
    return soma % 10 == 0


def _crc16(texto):
    crc = 0xFFFF
    for b in texto.encode():
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return f"{crc:04X}"


def _pix_copia_e_cola(referencia, valor_centavos):
    valor = f"{valor_centavos / 100:.2f}"
    corpo = ("000201" "010212" "26360014BR.GOV.BCB.PIX0114SIMULADO0000"
             f"520400005303986" f"54{len(valor):02d}{valor}" "5802BR" "5907CHERISH" "6009FORTALEZA"
             f"62{len(referencia[:20]) + 4:02d}05{len(referencia[:20]):02d}{referencia[:20]}" "6304")
    return corpo + _crc16(corpo)


def criar_pagamento(referencia, valor_centavos, forma, cartao=None):
    """Cria a cobrança. Para PIX devolve QR/código; para cartão decide na hora."""
    chave = vault.obter_segredo("stripe_api")  # a chave nunca sai do Vault/adaptador
    assert chave
    if forma == "pix":
        return {"id": referencia, "estado": "pendente",
                "pix_codigo": _pix_copia_e_cola(referencia, valor_centavos),
                "expira_em": time.time() + config.PIX_TEMPO_SEGUNDOS}
    numero = "".join(ch for ch in (cartao or {}).get("numero", "") if ch.isdigit())
    aprovado = len(numero) in (13, 14, 15, 16, 19) and _luhn(numero) and numero != CARTAO_RECUSADO
    return {"id": referencia, "estado": "aprovado" if aprovado else "recusado"}


# ---------- webhook ----------
def _assinatura(corpo, t):
    seg = vault.obter_segredo("stripe_webhook").encode()
    return hmac.new(seg, f"{t}.".encode() + corpo, hashlib.sha256).hexdigest()


def montar_evento(tipo, referencia):
    """Usado pela simulação: devolve (corpo_bytes, cabecalho_assinatura)."""
    corpo = json.dumps({"id": "evt_" + secrets.token_hex(8), "type": tipo, "referencia": referencia}).encode()
    t = int(time.time())
    return corpo, f"t={t},v1={_assinatura(corpo, t)}"


def verificar_assinatura(corpo, cabecalho, tolerancia=300):
    try:
        partes = dict(p.split("=", 1) for p in (cabecalho or "").split(","))
        t, v1 = int(partes["t"]), partes["v1"]
    except (KeyError, ValueError):
        return False
    return abs(time.time() - t) <= tolerancia and hmac.compare_digest(v1, _assinatura(corpo, t))
