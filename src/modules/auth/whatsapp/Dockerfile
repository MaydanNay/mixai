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

# Копируем package.json (без package-lock.json!)
COPY package.json ./

# Настраиваем npm и ставим зависимости
RUN npm config set fetch-retries 5 \
 && npm config set fetch-retry-mintimeout 20000 \
 && npm config set fetch-retry-maxtimeout 120000 \
 && npm install --verbose

# Копируем исходники
COPY whatsapp.js ./

# Создаем папки
RUN mkdir -p wa_session logs

# Указываем Puppeteer путь до системного Chromium
ENV PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser

EXPOSE 8070
CMD ["node", "whatsapp.js"]
