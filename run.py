"""Ponto de entrada: python run.py  →  http://127.0.0.1:5000"""
import os

from backend import config
from backend.app import criar_app
from backend.dados_demo import popular_se_vazio

app = criar_app()
if config.MODO_DEMO and popular_se_vazio():
    print("Dados de demonstração criados (veja README.md).")

if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "5000")), debug=False)
