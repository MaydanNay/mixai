# src/modules/auth/whatsapp/Dockerfile
FROM node:20-alpine

LABEL maintainer="MixAI <dev@mxr.kz>"
ENV NODE_ENV=production
ENV PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser
WORKDIR /app

# Устанавливаем системные зависимости для Chromium / Puppeteer и базовые утилиты
RUN apk add --no-cache \
    chromium \
    nss \
    freetype \
    harfbuzz \
    ca-certificates \
    ttf-freefont \
    curl \
    bash \
    && rm -rf /var/cache/apk/*

# Копируем только lockfile + manifest, чтобы использовать кэш docker'а при неизменных зависимостях
COPY package.json package-lock.json ./

# Надёжная установка зависимостей:
# 1) пробуем npm ci (чистая, быстpая и детерминированная установка)
# 2) если упало — fallback на npm install (production)
# 3) гарантированно ставим qrcode если по какой-то причине его нет
# 4) затем очищаем кеши и ненужные вещи
RUN set -eux; \
    # попытка deterministic install
    npm ci --production --silent --no-audit --no-fund \
      || (npm install --production --silent --no-audit --no-fund && npm install qrcode --no-audit --no-fund --silent); \
    # на всякий случай проверим, что пакет qrcode доступен, иначе установим
    node -e "try{require.resolve('qrcode'); process.exit(0);}catch(e){ process.exit(1); }" \
      || npm install qrcode --no-audit --no-fund --silent; \
    # удаляем dev зависимости если остались и очищаем кеш
    npm prune --production || true; \
    npm cache clean --force; \
    rm -rf /tmp/* /root/.npm /root/.cache

# Копируем приложение
COPY whatsapp.js ./whatsapp.js

# Создаём каталоги для сессий и логов, обеспечиваем владение пользователем node
RUN mkdir -p /app/wa_session /app/logs \
    && chown -R node:node /app/wa_session /app/logs /app/node_modules || true

# Переключаемся на непривилегированного пользователя (есть в официальном node image)
USER node

# Порт приложения
EXPOSE 8070

# Лёгкая команда запуска
CMD ["node", "whatsapp.js"]
