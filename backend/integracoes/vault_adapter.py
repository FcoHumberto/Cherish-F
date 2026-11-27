"""Adaptador do HashiCorp Vault (SIMULADO).

Guarda segredos (chaves de API, chave de assinatura) e cifra dados não sensíveis
(RNF04). Em produção, as chamadas abaixo seriam feitas ao Vault real (KV + Transit).
Aqui usa-se um arquivo local e uma cifra autenticada baseada só na biblioteca padrão,
apenas para demonstração da arquitetura.
"""
import base64
import hashlib
import hmac
import json
import secrets
import threading

from backend import config

_trava = threading.Lock()
_cache = {}


def _carregar():
    arq = config.caminho("vault_simulado.json")
    chave = str(arq)
    with _trava:
        if chave in _cache:
            return _cache[chave]
        if arq.exists():
            dados = json.loads(arq.read_text(encoding="utf-8"))
        else:
            dados = {
                "mestre": secrets.token_hex(32),
                "segredos": {
                    "flask": secrets.token_hex(32),
                    "auth0_jwt": secrets.token_hex(32),
                    "stripe_api": "sk_test_simulado_" + secrets.token_hex(8),
                    "stripe_webhook": "whsec_simulado_" + secrets.token_hex(16),
                    "postmark_token": "pm_simulado_" + secrets.token_hex(8),
                },
            }
            arq.write_text(json.dumps(dados, indent=2), encoding="utf-8")
            try:
                arq.chmod(0o600)
            except OSError:
                pass
        _cache[chave] = dados
        return dados


def obter_segredo(nome):
    return _carregar()["segredos"][nome]


def _chaves():
    mestre = bytes.fromhex(_carregar()["mestre"])
    return (hmac.new(mestre, b"enc", hashlib.sha256).digest(),
            hmac.new(mestre, b"mac", hashlib.sha256).digest())


def _fluxo(chave, nonce, tamanho):
    saida, i = b"", 0
    while len(saida) < tamanho:
        saida += hmac.new(chave, nonce + i.to_bytes(4, "big"), hashlib.sha256).digest()
        i += 1
    return saida[:tamanho]


def cifrar(texto):
    if not texto:
        return ""
    k_enc, k_mac = _chaves()
    dados = texto.encode("utf-8")
    nonce = secrets.token_bytes(16)
    cifrado = bytes(a ^ b for a, b in zip(dados, _fluxo(k_enc, nonce, len(dados))))
    tag = hmac.new(k_mac, nonce + cifrado, hashlib.sha256).digest()
    return "v1:" + base64.urlsafe_b64encode(nonce + tag + cifrado).decode()


def decifrar(token):
    if not token:
        return ""
    k_enc, k_mac = _chaves()
    bruto = base64.urlsafe_b64decode(token[3:].encode())
    nonce, tag, cifrado = bruto[:16], bruto[16:48], bruto[48:]
    if not hmac.compare_digest(tag, hmac.new(k_mac, nonce + cifrado, hashlib.sha256).digest()):
        raise ValueError("Dado cifrado corrompido")
    return bytes(a ^ b for a, b in zip(cifrado, _fluxo(k_enc, nonce, len(cifrado)))).decode("utf-8")


def cifrar_json(obj):
    return cifrar(json.dumps(obj, ensure_ascii=False))


def decifrar_json(token):
    return json.loads(decifrar(token)) if token else {}
