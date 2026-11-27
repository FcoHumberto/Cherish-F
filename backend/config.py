"""Configuração central do Cherish (valores de demonstração)."""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DADOS_DIR = Path(os.environ.get("CHERISH_DADOS", RAIZ / "dados"))

PIX_TEMPO_SEGUNDOS = int(os.environ.get("CHERISH_PIX_SEGUNDOS", "600"))  # RF21.3: 10 minutos
EVENTOS_SINCRONOS = os.environ.get("CHERISH_EVENTOS_SINCRONOS", "0") == "1"
AGENDADOR_ATIVO = os.environ.get("CHERISH_AGENDADOR", "1") == "1"
MODO_DEMO = os.environ.get("CHERISH_DEMO", "1") == "1"

MAX_IMAGEM_BYTES = 3 * 1024 * 1024
MAX_IMAGENS_PRODUTO = 4
CATEGORIAS = ["Casa", "Moda", "Eletrônicos", "Livros", "Esportes", "Beleza", "Brinquedos", "Outros"]
TIPOS_COMPROVANTE = {
    "nota_fiscal_fabricante": "Nota fiscal de aquisição de um fabricante",
    "nota_fiscal_materia_prima": "Nota fiscal de entrada de matéria-prima válida",
    "registro_producao": "Registro de produção",
}


def definir_dados_dir(caminho):
    """Troca a pasta de dados (usado nos testes)."""
    global DADOS_DIR
    DADOS_DIR = Path(caminho)


def caminho(nome):
    DADOS_DIR.mkdir(parents=True, exist_ok=True)
    return DADOS_DIR / nome
