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

# Копируем только package.json
COPY package.json ./

# Настраиваем npm на использование зеркала и таймауты
RUN npm config set registry https://registry.npmmirror.com/ \
 && npm config set fetch-retries 5 \
 && npm config set fetch-retry-mintimeout 20000 \
 && npm config set fetch-retry-maxtimeout 120000

# Устанавливаем зависимости через зеркало
RUN npm install --verbose --registry=https://registry.npmmirror.com/

# Копируем исходники
COPY whatsapp.js ./

# Создаем папки
RUN mkdir -p wa_session logs

# Указываем Puppeteer путь до системного Chromium
ENV PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser

EXPOSE 8070
CMD ["node", "whatsapp.js"]
