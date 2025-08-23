FROM node:20-alpine

# Устанавливаем Chromium и необходимые библиотеки
RUN apk add --no-cache \
    chromium \
    nss \
    freetype \
    harfbuzz \
    ca-certificates \
    ttf-freefont \
    && update-ca-certificates

WORKDIR /app

# Копируем package*.json заранее (для кэширования слоёв)
COPY package.json package-lock.json* ./

# Настраиваем npm (зеркало и таймауты)
RUN npm config set registry https://registry.npmmirror.com/ \
    && npm config set fetch-retries 5 \
    && npm config set fetch-retry-mintimeout 20000 \
    && npm config set fetch-retry-maxtimeout 120000

# Устанавливаем зависимости во время билда
# Если есть package-lock.json — используем npm ci для детерминированной установки
RUN if [ -f package-lock.json ]; then npm ci --production --no-audit --prefer-offline; else npm install --production --no-audit --prefer-offline; fi

# Доп. системные пакеты (если нужно)
RUN apk add --no-cache ca-certificates openssl \
    && update-ca-certificates

# Копируем весь код (после установки зависимостей, чтобы кэш слоёв работал)
COPY . .

# Создаем папки
RUN mkdir -p wa_session logs

# Указываем Puppeteer путь до системного Chromium (если нужен)
ENV PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser

EXPOSE 8070
CMD ["node", "whatsapp.js"]
