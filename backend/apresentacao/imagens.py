"""Elementos visuais gerados no servidor: imagem provisória de produto e QR Code simulado."""
import hashlib
from html import escape

_PALETAS = [("#F8D7E0", "#E9B5C7"), ("#D6E4F7", "#B3CBEE"), ("#E3D7F5", "#C9B5EA"),
            ("#FBEFC4", "#F2DE98"), ("#D4F0E2", "#AEE0C8"), ("#FBDCC6", "#F4C1A0")]


def svg_placeholder(nome, categoria, variante=0):
    c1, c2 = _PALETAS[(sum(map(ord, categoria or "x")) + variante) % len(_PALETAS)]
    inicial = escape((nome or "?").strip()[:1].upper())
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300" role="img" aria-label="{escape(nome)}">'
            f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c1}"/>'
            f'<stop offset="1" stop-color="{c2}"/></linearGradient></defs><rect width="400" height="300" fill="url(#g)"/>'
            f'<circle cx="{120 + variante * 60}" cy="90" r="46" fill="#ffffff" opacity=".35"/>'
            f'<text x="200" y="185" font-family="Georgia,serif" font-size="120" text-anchor="middle" fill="#5b3a4a" opacity=".75">{inicial}</text>'
            f'<text x="200" y="265" font-family="sans-serif" font-size="20" text-anchor="middle" fill="#5b3a4a" opacity=".8">{escape(categoria or "")}</text></svg>')


def qr_simulado_svg(texto, modulos=29):
    """Desenho com aparência de QR Code gerado a partir do código PIX (SIMULADO: não é escaneável)."""
    bits = []
    i = 0
    while len(bits) < modulos * modulos:
        for b in hashlib.sha256(f"{texto}:{i}".encode()).digest():
            bits.extend((b >> k) & 1 for k in range(8))
        i += 1
    grade = [[bits[y * modulos + x] for x in range(modulos)] for y in range(modulos)]

    def localizador(ox, oy):
        for y in range(-1, 8):
            for x in range(-1, 8):
                if 0 <= ox + x < modulos and 0 <= oy + y < modulos:
                    borda = x in (0, 6) or y in (0, 6)
                    miolo = 2 <= x <= 4 and 2 <= y <= 4
                    grade[oy + y][ox + x] = 1 if (0 <= x <= 6 and 0 <= y <= 6 and (borda or miolo)) else 0
    localizador(0, 0)
    localizador(modulos - 7, 0)
    localizador(0, modulos - 7)
    q = 2
    tam = modulos + 2 * q
    rects = "".join(f'<rect x="{x + q}" y="{y + q}" width="1" height="1"/>'
                    for y in range(modulos) for x in range(modulos) if grade[y][x])
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {tam} {tam}" role="img" '
            f'aria-label="QR Code PIX (simulado)" shape-rendering="crispEdges"><rect width="{tam}" height="{tam}" fill="#fff"/>'
            f'<g fill="#1E1B26">{rects}</g></svg>')
