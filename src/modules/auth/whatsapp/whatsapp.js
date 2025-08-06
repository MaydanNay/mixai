const fs = require('fs');
const qrcode = require('qrcode');
const winston = require('winston');
const express = require('express');
const fetch = require('node-fetch').default;
const { Client, LocalAuth } = require('whatsapp-web.js');

const app = express();
app.use(express.json());

const PORT = 8070;
const clients = new Map();

// Настройка логгера
if (!fs.existsSync('logs')) fs.mkdirSync('logs');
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

function getOrCreateClient(userId) {
     if (!clients.has(userId)) {

          // Папка сессий для каждого userId
          const SESSION_DIR = `/app/wa_session/${userId}`;
          if (!fs.existsSync(SESSION_DIR)) fs.mkdirSync(SESSION_DIR, { recursive: true });

          const client = new Client({
               authStrategy: new LocalAuth({ dataPath: SESSION_DIR }),
               puppeteer: { headless: true, args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage'] }
          });

          const state = { client, lastQrDataUrl: null, isReady: false };
          clients.set(userId, state);

          // Когда приходит QR
          client.on('qr', qr => {
               qrcode.toDataURL(qr).then(url => state.lastQrDataUrl = url);
          });

          // После сканирования
          client.on('authenticated', session => {
               state.lastQrDataUrl = null;
               fetch(`https://mxr.kz/wa/scan/${userId}`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ session, timestamp: Date.now() })
               }).catch(e => logger.warn('message POST failed', { error: e }));
          });

          client.on('ready', () => {
               state.isReady = true;
          });

          client.on('message', msg => {
               fetch(`https://mxr.kz/wa/message/${userId}`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                         from: msg.from,
                         body: msg.body,
                         timestamp: msg.timestamp,
                         isGroup: msg.from.endsWith('@g.us')
                    })
               }).catch(e => logger.warn('POST /wa/message failed', { error: e.message }))

          });
          client.initialize();
     }
     return clients.get(userId);
}

// Отдаём HTML с QR-кодом для конкретного пользователя
app.get('/wa/qr/:userId', (req, res) => {
     const { userId } = req.params;
     const { lastQrDataUrl, isReady } = getOrCreateClient(userId);

     if (isReady) {
          return res.redirect(`/wa/success/${userId}`);
     }
     if (!lastQrDataUrl) {
          return res.send(`<h2>Ожидаем генерации QR для <b>${userId}</b>…</h2>`);
     }
     // Полный HTML с авто-проверкой статуса и редиректом
     // res.send(`
     //      <!DOCTYPE html>
     //      <html lang="ru">
     //      <head><meta charset="UTF-8"><title>QR для ${userId}</title></head>
     //      <body style="text-align:center;padding:2rem;font-family:sans-serif">
     //           <h2>Сканируйте QR для <b>${userId}</b></h2>
     //           <img src="${lastQrDataUrl}" alt="QR">
     //           <script>
     //                setInterval(() => {
     //                     fetch('/wa/status/${userId}')
     //                          .then(r => r.json())
     //                          .then(s => { if (s.ready) window.location = '/wa/success/${userId}'; });
     //                }, 3000);
     //           </script>
     //      </body>
     //      </html>
     // `);
     res.send(`
          <!DOCTYPE html>
          <html lang="ru">
          <head>
               <meta charset="UTF-8">
               <meta name="viewport" content="width=device-width,initial-scale=1">
               <title>QR для ${userId}</title>
               <style>
               body { font-family: sans-serif; text-align: center; padding: 2rem; }
               .qr-container { margin: 1.5rem 0; }
               .instructions { text-align: left; display: inline-block; max-width: 300px; margin-top: 2rem; }
               .instructions h3 { margin-bottom: 0.5rem; }
               .instructions ol { padding-left: 1.2rem; }
               </style>
          </head>
          <body>
               <h2>Сканируйте QR-код для <b>${userId}</b></h2>
               <div class="qr-container">
               <img src="${lastQrDataUrl}" alt="QR для авторизации">
               </div>

               <div class="instructions">
               <h3>Как подключить:</h3>
               <ol>
                    <li>Откройте WhatsApp на телефоне.</li>
                    <li>Перейдите в «Настройки» → «Связанные устройства».</li>
                    <li>Нажмите «Привязать устройство».</li>
                    <li>Сканируйте этот QR-код.</li>
               </ol>
               </div>

               <script>
               // каждые 3 секунды проверяем, готов ли клиент
               setInterval(() => {
                    fetch('/wa/status/${userId}')
                    .then(r => r.json())
                    .then(s => {
                    if (s.ready) {
                         window.location = '/wa/success/${userId}';
                    }
                    });
               }, 3000);
               </script>
          </body>
          </html>
     `);
});

// Проверка готовности
app.get('/wa/status/:userId', (req, res) => {
     const { isReady } = getOrCreateClient(req.params.userId);
     res.json({ ready: isReady });
});

// Успех
app.get('/wa/success/:userId', (req, res) => {
     res.send(`
          <!DOCTYPE html>
          <html lang="ru">
               <head>
                    <meta charset="UTF-8">
                    <title>Успех</title>
               </head>
               <body style="text-align:center;padding:2rem;font-family:sans-serif">
                    <h2>🎉 Пользователь <b>${req.params.userId}</b> успешно авторизован!</h2>
               </body>
          </html>
     `);
});

// Запускаем веб‑сервер
app.listen(PORT, '0.0.0.0', () => {
     logger.info(`WhatsApp-multi listening`);
});