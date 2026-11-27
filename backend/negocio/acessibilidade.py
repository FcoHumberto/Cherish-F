"""Opções de acessibilidade (RF30, RF31, RNF06): fonte, itens por página e cores de botões."""
from backend.negocio import validacoes

TAMANHOS_FONTE = {"pequeno": 14, "medio": 16, "grande": 18, "muito_grande": 21}
PRODUTOS_POR_VEZ = [6, 12, 24, 48]
TEXTO_ESCURO, TEXTO_CLARO = "#1E1B26", "#FFFFFF"

# Presets pastéis (RN07) pensados para diferentes tipos de daltonismo.
PRESETS = {
    "padrao": {"nome": "Padrão (rosa e azul)", "avancar": "#F4B8C5", "voltar": "#BFD4F2"},
    "azul_laranja": {"nome": "Azul e laranja", "avancar": "#9CC5F0", "voltar": "#F8C99A"},
    "roxo_amarelo": {"nome": "Roxo e amarelo", "avancar": "#CDB8F0", "voltar": "#F6EBA0"},
    "azul_amarelo": {"nome": "Azul e amarelo", "avancar": "#A7C7F5", "voltar": "#F7E08F"},
}


def _lum(h):
    def canal(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * canal(r) + 0.7152 * canal(g) + 0.0722 * canal(b)


def contraste(h1, h2):
    a, b = sorted((_lum(h1), _lum(h2)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def cor_de_texto(fundo):
    """Escolhe o texto (escuro/claro) com maior contraste (meta WCAG 4.5:1)."""
    return TEXTO_ESCURO if contraste(fundo, TEXTO_ESCURO) >= contraste(fundo, TEXTO_CLARO) else TEXTO_CLARO


def css_variaveis(prefs):
    cores = prefs["cores_botoes"]
    av, vo = cores["avancar"], cores["voltar"]
    fs = TAMANHOS_FONTE.get(prefs["tamanho_fonte"], 16)
    return (f":root{{--fs:{fs}px;--btn-avancar:{av};--btn-avancar-texto:{cor_de_texto(av)};"
            f"--btn-voltar:{vo};--btn-voltar-texto:{cor_de_texto(vo)}}}")


def cores_validas(preset, avancar, voltar):
    """Resolve as cores: preset ou HEX avançado (RF31.2/RF31.3)."""
    if preset in PRESETS:
        p = PRESETS[preset]
        return {"preset": preset, "avancar": p["avancar"], "voltar": p["voltar"]}
    if preset == "avancado" and validacoes.hex_valido(avancar) and validacoes.hex_valido(voltar):
        return {"preset": "avancado", "avancar": avancar.upper(), "voltar": voltar.upper()}
    return None
