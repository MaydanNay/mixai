# src/modules/auth/whatsapp/Dockerfile
FROM node:20-alpine AS build

LABEL maintainer="MixAI <dev@mxr.kz>"
ENV NODE_ENV=production
ENV PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser
WORKDIR /app

# системные зависимости для chromium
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

# копируем только манифесты (лучше кэширование)
COPY package.json package-lock.json ./

# Устанавливаем зависимости (чтобы не терять вывод — не используем --silent)
RUN set -eux; \
    echo "==> npm ci start"; \
    npm ci --production --no-audit --no-fund || (echo "npm ci failed, trying npm install"; npm install --production --no-audit --no-fund); \
    echo "==> npm install/check qrcode if missing"; \
    node -e "try{require.resolve('qrcode'); console.log('qrcode ok'); process.exit(0);}catch(e){console.error('qrcode missing'); process.exit(1)}" \
      || npm install qrcode --no-audit --no-fund; \
    echo "==> ls node_modules (preview)"; ls -la node_modules | head -n 200; \
    echo "==> qrcode package.json if exists"; [ -f node_modules/qrcode/package.json ] && cat node_modules/qrcode/package.json || echo "no qrcode/package.json"; \
    npm prune --production || true; \
    npm cache clean --force || true

# копируем приложение
COPY whatsapp.js ./whatsapp.js

# создаём каталоги и даём права
RUN mkdir -p /app/wa_session /app/logs \
    && chown -R node:node /app

# финальный образ — тот же, но переключаемся на node-юзера
FROM node:20-alpine AS runtime
WORKDIR /app

# копируем только нужное из build-стейджа
COPY --from=build /app /app

USER node
EXPOSE 8070
CMD ["node", "whatsapp.js"]
