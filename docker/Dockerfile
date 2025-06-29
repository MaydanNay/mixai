FROM python:3.13-slim-bookworm

# 1) Немного «прокачиваем» OS-патчи
RUN  apt-get update \
      && apt-get install -y postgresql-client \
      && rm -rf /var/lib/apt/lists/*

# 2) Рабочая папка
WORKDIR /app

# 3) Копируем зависимости
COPY requirements.txt wait-for-pg.sh ./

RUN chmod +x wait-for-pg.sh \
    && pip install --no-cache-dir -r requirements.txt \
    && mkdir -p ssl

# 5) Копируем исходники приложения
COPY src/ src/
COPY .uploads/ uploads/

ENV SSL_CERTFILE=/app/ssl/fullchain.pem
ENV SSL_KEYFILE=/app/ssl/localhost-key.pem

# 6) Запуск приложения
# CMD ["bash", "-lc", "./wait-for-pg.sh db 5432 30 -- \
#     uvicorn src.app:app --host 0.0.0.0 --port 8080 \
#     ${SSL_CERTFILE:+--ssl-certfile $SSL_CERTFILE} \
#     ${SSL_KEYFILE:+--ssl-keyfile $SSL_KEYFILE}"]


CMD ["bash","-lc", "\
    ./wait-for-pg.sh db 5432 30 -- \
    if [ -f \"$SSL_CERTFILE\" ] && [ -f \"$SSL_KEYFILE\" ]; then \
        SSL_ARGS=\"--ssl-certfile $SSL_CERTFILE --ssl-keyfile $SSL_KEYFILE\"; \
    else \
        SSL_ARGS=\"\"; \
    fi; \
    uvicorn src.app:app --host 0.0.0.0 --port 8080 $SSL_ARGS \
"]