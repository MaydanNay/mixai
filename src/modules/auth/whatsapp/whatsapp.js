const express = require('express');
const { Client, LocalAuth } = require('whatsapp-web.js');
const qrcode = require('qrcode');

const app = express();
const PORT = 3000;
const QR_PATH = '/wa/qr';

let lastQrDataUrl = null;

// 1) Настраиваем WhatsApp‑клиент
const client = new Client({
     authStrategy: new LocalAuth(),
     puppeteer: {
          headless: true,
          args: ['--no-sandbox', '--disable-setuid-sandbox']
     }
});

// 2) Получаем QR и конвертим в DataURL
client.on('qr', qr => {
     qrcode.toDataURL(qr).then(url => {
          lastQrDataUrl = url;
          console.log(`QR обновлён — откройте в браузере http://localhost:${PORT}${QR_PATH}`);
     }).catch(err => console.error('Ошибка генерации QR:', err));
});

// 3) Когда сессия готова
client.on('ready', () => {
     console.log('✅ WhatsApp клиент готов!');
});

// 4) Обработка входящих сообщений
client.on('message', msg => {
     console.log(`Получено сообщение от ${msg.from}: ${msg.body}`);
     if (msg.body.toLowerCase() === 'hi') {
          msg.reply('Привет! Как дела?');
     }
});

// 5) Инициализируем клиента
client.initialize();

// 6) Эндпоинт для показа QR в браузере
app.get(QR_PATH, (req, res) => {
     if (!lastQrDataUrl) {
          return res.send('QR ещё не сгенерирован. Подождите пару секунд после старта.');
     }
     res.send(`
          <!DOCTYPE html>
          <html lang="ru">
               <head>
                    <meta charset="UTF-8">
                    <title>WhatsApp QR</title>
                    <style>
                         body { text-align:center;font-family:sans-serif; padding:2rem; }
                         img { margin-top:1rem; }
                    </style>
               </head>
               <body>
                    <h2>Сканируйте QR‑код в WhatsApp</h2>
                    <img src="${lastQrDataUrl}" alt="WhatsApp QR">
               </body>
          </html>
     `);
});

// 7) Запускаем веб‑сервер
app.listen(PORT, '0.0.0.0', () => {
     console.log(`Express запущен на http://localhost:${PORT}${QR_PATH}`);
});

// 8) Функция отправки сообщения (если нужна где-то ещё)
async function sendMessage(toNumber, text) {
    const chatId = `${toNumber}@c.us`;
    await client.sendMessage(chatId, text);
    console.log(`Сообщение "${text}" отправлено на ${toNumber}`);
}

module.exports = { sendMessage };
