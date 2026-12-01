"""Configuração central do Cherish (valores de demonstração)."""
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DADOS_DIR = Path(os.environ.get("CHERISH_DADOS", RAIZ / "dados"))

# PostgreSQL: o Render injeta DATABASE_URL. Sem ela, usa SQLite local (desenvolvimento e testes).
DATABASE_URL = os.environ.get("DATABASE_URL", "")
EM_PRODUCAO = bool(os.environ.get("RENDER")) or os.environ.get("CHERISH_PRODUCAO") == "1"
_FUSO = timezone(timedelta(hours=-3))  # horário de Brasília/Fortaleza (sem horário de verão)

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


def usa_postgres():
    return DATABASE_URL.startswith(("postgres://", "postgresql://"))


def definir_database_url(url):
    """Troca o banco (usado nos testes)."""
    global DATABASE_URL
    DATABASE_URL = url or ""


def agora():
    """Data/hora atual (horário de Brasília), sem fuso, como gravada no banco."""
    return datetime.now(_FUSO).replace(tzinfo=None, microsecond=0)


def definir_dados_dir(caminho):
    """Troca a pasta de dados (usado nos testes)."""
    global DADOS_DIR
    DADOS_DIR = Path(caminho)


def caminho(nome):
    DADOS_DIR.mkdir(parents=True, exist_ok=True)
    return DADOS_DIR / nome
