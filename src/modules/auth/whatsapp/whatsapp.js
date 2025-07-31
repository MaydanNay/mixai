const fs = require('fs');
const path = require('path');
const express = require('express');
const { Client, LocalAuth } = require('whatsapp-web.js');
const qrcode = require('qrcode');
const winston = require('winston');

// в whatsapp.js, перед созданием логгера
if (!fs.existsSync('logs')) fs.mkdirSync('logs');
const SESSION_DIR = '/app/wa_session';
if (!fs.existsSync(SESSION_DIR)) fs.mkdirSync(SESSION_DIR, { recursive: true });

// Настройка логгера Winston
const logger = winston.createLogger({
     level: 'debug',
     format: winston.format.combine(
          winston.format.timestamp({ format: 'YYYY-MM-DD HH:mm:ss' }),
          winston.format.printf(
               ({ timestamp, level, message, meta }) =>
               `${timestamp} [${level.toUpperCase()}] ${message}` + (meta ? ` ${JSON.stringify(meta)}` : '')
          )
     ),
     transports: [
          new winston.transports.Console(),
          new winston.transports.File({ filename: 'logs/whatsapp.log' })
     ],
});

const app = express();
const PORT = 8070;
const QR_PATH = '/wa/qr';
let lastQrDataUrl = null;
let isReady = false;

// Настраиваем WhatsApp‑клиент
const client = new Client({
     authStrategy: new LocalAuth({ dataPath: SESSION_DIR }),
     puppeteer: { 
          headless: true, 
          executablePath: process.env.PUPPETEER_EXECUTABLE_PATH || '/usr/bin/chromium-browser',
          args: ['--no-sandbox', '--disable-setuid-sandbox'] 
     }
});

// Получаем QR и конвертим в DataURL
client.on('qr', qr => {
     qrcode.toDataURL(qr).then(url => {
          lastQrDataUrl = url;
          logger.info('QR code generated', { length: qr.length });
     }).catch(err => logger.error('Failed to generate QR DataURL', { error: err.message }));
});

// Пользователь отсканировал (аутентификация успешна)
client.on('authenticated', session => {
     logger.info('WhatsApp authenticated', { session });
     lastQrDataUrl = null;
});

// Ошибка аутентификации (например, неправильный QR или тайм-аут)
client.on('auth_failure', msg => {
     logger.warn('Authentication failure', { message: msg });
});

// Когда сессия готова
client.on('ready', () => {
     isReady = true;
     logger.info('✅ WhatsApp client is ready');
     lastQrDataUrl = null;

     // Контакты
     client.getContacts().then(contacts => {
          // contacts — массив объектов Contact: { id, name, pushname, isBusiness, ... }
          logger.info(`Всего контактов: ${contacts.length}`);
          logger.debug('Контакты:', { contacts });
          logger.info('Контакты:', { contacts: JSON.stringify(contacts, null, 2) });
     });

     // Чаты
     client.getChats().then(chats => {
          // chats — массив Chat: { id, name, unreadCount, timestamp, ... }
          logger.info(`Чатов в сессии: ${chats.length}`);
     });

     // История переписки
     client.getChats().then(chats => {
          const chat = chats.find(c => c.id._serialized === '79161234567-123456@g.us');
          if (chat) {
               chat.fetchMessages({ limit: 50 }).then(messages => {
                    // последние 50 сообщений в этом чате
                    logger.info(messages);
               });
          }
     });
});

// Входящие в реальном времени
client.on('message', msg => {
     logger.debug('Incoming message', { from: msg.from, body: msg.body });
     if (msg.body.toLowerCase() === 'hi') {
          msg.reply('Привет! Как дела?')
               .then(() => logger.debug('Replied to hi', { to: msg.from }))
               .catch(err => logger.error('Failed to send reply', { error: err.message }));
     }
});

// Инициализируем клиента
client.initialize();

// Эндпоинт для показа QR в браузере
app.get(QR_PATH, (req, res) => {
     if (isReady) return res.redirect('/wa/success');
     
     if (lastQrDataUrl) {
          return res.send(`
               <!DOCTYPE html>
               <html lang="ru">
                    <head>
                         <meta charset="UTF-8">
                         <link rel="icon" type="image/x-icon" href="/common/favicons/favicon.ico">
                         <title>WhatsApp QR</title>
                         <style>
                              body { text-align:center; font-family:sans-serif; padding:2rem; }
                              img { margin-top:1rem; }
                         </style>
                    </head>
                    <body>
                         <h2>Сканируйте QR‑код в WhatsApp</h2>
                         <img src="${lastQrDataUrl}" alt="WhatsApp QR">
                    </body>
               </html>
               <script>
                    setInterval(() => {
                         fetch('/wa/status').then(r => r.json()).then(s => {
                              if (s.ready) window.location = '/wa/success';
                         });
                    }, 3000);
               </script>
          `);
     }
     return res.send(`
          <h2>Пожалуйста, подождите…</h2>
          <p>Сервер ещё инициализируется.</p>
     `);
});

app.get('/wa/status', (req, res) => {
     res.json({ ready: isReady });
});

app.get('/wa/success', (req, res) => {
     res.send(`
          <!DOCTYPE html>
          <html lang="ru">
               <head>
                    <meta charset="UTF-8">
                    <link rel="icon" type="image/x-icon" href="/common/favicons/favicon.ico">
                    <title>WhatsApp Ready</title>
               </head>
               <body style="text-align:center;font-family:sans-serif;padding:2rem">
                    <h2>✅ WhatsApp client is ready!</h2>
                    <p>Сессия сохранена, QR-код больше не нужен.</p>
               </body>
          </html>
     `);
});


// Запускаем веб‑сервер
app.listen(PORT, '0.0.0.0', () => {
     logger.info(`Express server listening at http://localhost:${PORT}${QR_PATH}`);
});

// Функция отправки сообщения (если нужна где-то ещё)
async function sendMessage(toNumber, text) {
     try {
          const chatId = `${toNumber}@c.us`;
          await client.sendMessage(chatId, text);
          logger.info('Message sent', { to: toNumber, text });
     } catch (err) {
          logger.error('Failed to send message', { to: toNumber, error: err.message });
     }
}
module.exports = { sendMessage };
