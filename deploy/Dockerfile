FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV CHERISH_DEMO=0 PORT=8000
EXPOSE 8000
# Defina DATABASE_URL e CHERISH_VAULT_MESTRE (e os demais segredos) ao executar o container.
CMD ["sh", "-c", "gunicorn run:app --workers 2 --threads 4 --timeout 60 --bind 0.0.0.0:${PORT}"]
