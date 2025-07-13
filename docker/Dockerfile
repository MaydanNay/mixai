FROM python:3.13-slim-bookworm

# 1) Обновляем OS-патчи и ставим postgresql-client
RUN apt-get update \
    && apt-get install -y postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# 2) Рабочая папка
WORKDIR /app

# 3) Копируем зависимости и ставим их, одновременно создаём папки для загрузок
COPY requirements.txt wait-for-pg.sh ./
RUN chmod +x wait-for-pg.sh \
    && pip install --no-cache-dir -r requirements.txt \
    && mkdir -p .uploads/business_profile .uploads/manager_profile .download

# 4) Копируем исходники
COPY src/ src/

# 5) Запуск приложения: ждём БД и стартуем uvicorn без SSL
CMD ["bash","-lc","\
    ./wait-for-pg.sh db 5432 30 -- \
    uvicorn src.app:app --host 0.0.0.0 --port 8080\
"]
