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

# 6) Запуск приложения
CMD ["./wait-for-pg.sh", "db", "5432", "maydan", "30", "--", "uvicorn", "src.app:app", "--host", "0.0.0.0", "--port", "8080", "--ssl-certfile", "/app/ssl/localhost.pem", "--ssl-keyfile", "/app/ssl/localhost.key.pem"]
