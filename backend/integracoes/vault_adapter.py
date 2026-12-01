"""Adaptador do HashiCorp Vault (SIMULADO).

Guarda segredos (chaves de API, chave de assinatura) e cifra dados não sensíveis (RNF04).

Onde ficam os segredos:
- Em produção (Render): variáveis de ambiente `CHERISH_VAULT_MESTRE`, `CHERISH_SEGREDO_FLASK`,
  `CHERISH_SEGREDO_JWT`, `CHERISH_STRIPE_API`, `CHERISH_STRIPE_WEBHOOK`, `CHERISH_POSTMARK_TOKEN`.
  A chave mestra NÃO pode mudar, senão os dados cifrados no PostgreSQL deixam de ser legíveis.
- Em desenvolvimento (SQLite): arquivo local `dados/vault_simulado.json`, criado automaticamente.
"""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import threading

from backend import config

_trava = threading.Lock()
_cache = {}

_VARIAVEIS = {"flask": "CHERISH_SEGREDO_FLASK", "auth0_jwt": "CHERISH_SEGREDO_JWT", "stripe_api": "CHERISH_STRIPE_API",
              "stripe_webhook": "CHERISH_STRIPE_WEBHOOK", "postmark_token": "CHERISH_POSTMARK_TOKEN"}


def _novos_segredos():
    return {"flask": secrets.token_hex(32), "auth0_jwt": secrets.token_hex(32),
            "stripe_api": "sk_test_simulado_" + secrets.token_hex(8),
            "stripe_webhook": "whsec_simulado_" + secrets.token_hex(16),
            "postmark_token": "pm_simulado_" + secrets.token_hex(8)}


def _de_arquivo():
    arq = config.caminho("vault_simulado.json")
    if arq.exists():
        return json.loads(arq.read_text(encoding="utf-8"))
    dados = {"mestre": secrets.token_hex(32), "segredos": _novos_segredos()}
    arq.write_text(json.dumps(dados, indent=2), encoding="utf-8")
    try:
        arq.chmod(0o600)
    except OSError:
        pass
    return dados


def _carregar():
    chave = (config.DATABASE_URL, str(config.DADOS_DIR), tuple(os.environ.get(v) for v in (*_VARIAVEIS.values(), "CHERISH_VAULT_MESTRE")))
    with _trava:
        if chave in _cache:
            return _cache[chave]
        mestre_env = os.environ.get("CHERISH_VAULT_MESTRE")
        if config.usa_postgres() and not mestre_env:
            raise RuntimeError(
                "Defina a variável de ambiente CHERISH_VAULT_MESTRE (valor secreto e fixo). Sem ela, os dados cifrados "
                "no PostgreSQL ficariam ilegíveis a cada novo deploy.")
        base = _de_arquivo() if not (mestre_env and all(os.environ.get(v) for v in _VARIAVEIS.values())) else {"segredos": {}}
        segredos = {k: os.environ.get(v) or base["segredos"].get(k) or _novos_segredos()[k] for k, v in _VARIAVEIS.items()}
        dados = {"mestre": mestre_env or base["mestre"], "segredos": segredos}
        _cache[chave] = dados
        return dados


def obter_segredo(nome):
    return _carregar()["segredos"][nome]


def _mestre_bytes(valor):
    return bytes.fromhex(valor) if re.fullmatch(r"[0-9a-fA-F]{64}", valor) else hashlib.sha256(valor.encode()).digest()


def _chaves():
    mestre = _mestre_bytes(_carregar()["mestre"])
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
