FROM python:3.13-slim-bookworm

# 1) «Прокачиваем» OS‑патчи и устанавливаем client
RUN apt-get update \
 && apt-get install -y postgresql-client \
 && rm -rf /var/lib/apt/lists/*

# 2) Рабочая папка
WORKDIR /app

# 3) Копируем зависимости и ставим их, одновременно создаём папки
COPY requirements.txt wait-for-pg.sh ./
RUN chmod +x wait-for-pg.sh \
 && pip install --no-cache-dir -r requirements.txt \
 && mkdir -p ssl .uploads/business_profile .uploads/manager_profile .download

# 4) Копируем исходники
COPY src/ src/

# 5) Копируем SSL‑файлы (если лежат рядом с Dockerfile)
COPY fullchain.pem ssl/fullchain.pem
COPY localhost-key.pem ssl/localhost-key.pem

# 6) Переменные окружения для SSL
ENV SSL_CERTFILE=/app/ssl/fullchain.pem
ENV SSL_KEYFILE=/app/ssl/localhost-key.pem

# 7) Запуск приложения
CMD ["bash","-lc","\
  if [ -f \"$SSL_CERTFILE\" ] && [ -f \"$SSL_KEYFILE\" ]; then \
    SSL_ARGS=\"--ssl-certfile $SSL_CERTFILE --ssl-keyfile $SSL_KEYFILE\"; \
  else \
    SSL_ARGS=\"\"; \
  fi && \
  ./wait-for-pg.sh db 5432 30 -- uvicorn src.app:app --host 0.0.0.0 --port 8080 $SSL_ARGS\
"]
