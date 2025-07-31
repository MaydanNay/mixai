FROM node:20-alpine

WORKDIR /app

# Копируем только нужное
COPY package.json package-lock.json ./
RUN npm install --production

COPY whatsapp.js ./

# Создадим папку для логов, сессии и т.п.
RUN mkdir -p wa_session logs

EXPOSE 8070

CMD ["node", "whatsapp.js"]
