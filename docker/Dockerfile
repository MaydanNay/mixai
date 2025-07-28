FROM python:3.13-slim-bookworm

# Обновляем OS‑пакеты, ставим Chromium + chromium-driver + postgresql-client
RUN apt-get update \
    && apt-get install -y \
        chromium \
        chromium-driver \
        fonts-liberation \
        libnss3 \
        libxss1 \
        libatk-bridge2.0-0 \
        libgtk-3-0 \
        postgresql-client \
        curl \
        gnupg \
    && rm -rf /var/lib/apt/lists/* \
    && ln -sf /usr/bin/chromium /usr/bin/chromium-browser \
    && ls -l /usr/bin/chromedriver

# --- Устанавливаем Node.js 20.x + npm ---
RUN curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

# Рабочая папка
WORKDIR /app

# Копируем зависимости и ставим их
COPY requirements.txt wait-for-pg.sh ./
RUN chmod +x wait-for-pg.sh \
    && pip install --no-cache-dir -r requirements.txt \
    && mkdir -p .uploads/business .uploads/manager .download

# --- Копируем Node‑модуль и ставим JS‑зависимости ---
# Предполагаем, что в контексте билда рядом с Dockerfile лежит папка src
# со всем вашим исходниками
COPY src/modules/auth/whatsapp/package.json \
     src/modules/auth/whatsapp/package-lock.json \
     src/modules/auth/whatsapp/whatsapp.js \
     src/modules/auth/whatsapp/
WORKDIR /app/src/modules/auth/whatsapp
RUN npm install --production
EXPOSE 3000

# Возвращаемся в корень приложения
WORKDIR /app

# Копируем исходники
COPY src/ src/

RUN npm install -g concurrently

# Запуск приложения
CMD ["bash","-lc","\
  ./wait-for-pg.sh db 5432 30 -- \
  concurrently \"node src/modules/auth/whatsapp/whatsapp.js\" \"uvicorn src.app:app --host 0.0.0.0 --port 8080\" \
"]