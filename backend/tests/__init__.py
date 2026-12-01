import os

# Precisam ser definidos antes de qualquer importação de backend.config
os.environ["CHERISH_EVENTOS_SINCRONOS"] = "1"
os.environ["CHERISH_AGENDADOR"] = "0"
os.environ.setdefault("CHERISH_VAULT_MESTRE", "chave-mestra-somente-para-testes")
# Para rodar a suíte contra um PostgreSQL de verdade:
#   TEST_DATABASE_URL=postgresql://usuario:senha@localhost/cherish_teste python -m unittest discover -s backend/tests -t .
# (o banco informado terá os dados APAGADOS a cada teste: use um banco só de testes)
