FROM node:20-alpine

# Устанавливаем Chromium и необходимые библиотеки
RUN apk add --no-cache \
    chromium \
    nss \
    freetype \
    harfbuzz \
    ca-certificates \
    ttf-freefont

WORKDIR /app

# Копируем только нужное
COPY package.json package-lock.json ./

# Устанавливаем ВСЕ зависимости 
RUN npm ci
# RUN npm install --production

COPY whatsapp.js ./

# Создадим папку для логов, сессии и т.п.
RUN mkdir -p wa_session logs

# Указываем Puppeteer путь до системного Chromium
ENV PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser

EXPOSE 8070
CMD ["node", "whatsapp.js"]
