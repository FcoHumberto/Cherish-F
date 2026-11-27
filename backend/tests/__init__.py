import os

# Precisa ser definido antes de qualquer importação de backend.config
os.environ["CHERISH_EVENTOS_SINCRONOS"] = "1"
os.environ["CHERISH_AGENDADOR"] = "0"
