import re
import unicodedata

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def somente_digitos(t):
    return "".join(c for c in (t or "") if c.isdigit())


def email_valido(e):
    return bool(_EMAIL.match(e or ""))


def normalizar_telefone(t):
    """Retorna só dígitos (13: +XX XX XXXXX-XXXX) ou None. 11 dígitos assume DDI 55."""
    d = somente_digitos(t)
    if len(d) == 11:
        d = "55" + d
    return d if len(d) == 13 else None


def formatar_telefone(d):
    d = somente_digitos(d)
    return f"+{d[:2]} ({d[2:4]}) {d[4:9]}-{d[9:13]}" if len(d) == 13 else d


def senha_forte(s):
    return len(s or "") >= 8 and any(c.isalpha() for c in s) and any(c.isdigit() for c in s)


def cpf_valido(cpf):
    d = somente_digitos(cpf)
    if len(d) != 11 or len(set(d)) == 1:
        return False
    for n in (9, 10):
        soma = sum(int(d[i]) * (n + 1 - i) for i in range(n))
        if (soma * 10 % 11) % 10 != int(d[n]):
            return False
    return True


def luhn(numero):
    d = somente_digitos(numero)
    if len(d) < 13:
        return False
    soma = 0
    for i, c in enumerate(reversed(d)):
        n = int(c)
        if i % 2:
            n = n * 2 - 9 if n * 2 > 9 else n * 2
        soma += n
    return soma % 10 == 0


def hex_valido(h):
    return bool(re.fullmatch(r"#[0-9A-Fa-f]{6}", h or ""))


def sem_acentos(t):
    return "".join(c for c in unicodedata.normalize("NFD", t or "") if unicodedata.category(c) != "Mn").lower()


def brl(centavos):
    v = f"{centavos / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {v}"
