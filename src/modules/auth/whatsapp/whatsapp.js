const fs = require('fs');
const path = require('path');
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

const cors = require('cors');
app.use(cors({
     origin: 'https://mxr.kz', credentials: true
}));


// Эндпоинт для логаута - уничтожаем Client и удаляем сессию
app.post('/wa/logout/:userId', async (req, res) => {
     const { userId } = req.params;
     const SESSION_DIR = `/app/wa_session/${userId}`;

     // Убиваем Puppeteer-клиент
     const state = clients.get(userId);
     if (state && state.client) {
          try {
               await state.client.destroy();
          } catch(e) {
               logger.warn('Ошибка при destroy()', e);
          }
          clients.delete(userId);
     }

     // Удаляем папку сессии на диске
     if (fs.existsSync(SESSION_DIR)) {
          try {
               fs.rmSync(SESSION_DIR, { recursive: true, force: true });
          } catch (e) {
               logger.warn(`Не смог удалить ${SESSION_DIR}: ${e.message}`);
          }
     }
     return res.json({ status: 'ok' });
});


function getOrCreateClient(userId) {
     if (!clients.has(userId)) {
          const SESSION_DIR = `/app/wa_session/${userId}`;

          // Полностью удаляем старую сессию
          if (fs.existsSync(SESSION_DIR)) {
               try { fs.rmSync(SESSION_DIR, { recursive: true, force: true }); }
               catch (e) { logger.warn(`Не смог удалить папку сессии: ${e.message}`); }
          }
          fs.mkdirSync(SESSION_DIR, { recursive: true });

          const client = new Client({
               authStrategy: new LocalAuth({ dataPath: SESSION_DIR }),
               puppeteer: { 
                    headless: true, 
                    args: [
                         '--no-sandbox', 
                         '--disable-setuid-sandbox', 
                         '--disable-dev-shm-usage',
                         `--user-data-dir=${SESSION_DIR}`
                    ]
               }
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

          client.on('ready', async () => {
               state.isReady = true;

               // Номер и имя текущего аккаунта
               const wid = client.info.wid._serialized;
               const phone = wid.split('@')[0];
               const name = client.info.pushname;
               
               let isBusiness = false;
               let avatarUrl = null;
               try {
                    const meContact = await client.getContactById(wid);
                    isBusiness = !!(meContact && meContact.isBusiness);
                    avatarUrl = await client.getProfilePicUrl(wid).catch(() => null);
               } catch (e) {
                    logger.warn('Не удалось получить профиль/аватар', e);
               }

               fetch(`https://mxr.kz/wa/profile/${userId}`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ 
                         phone, 
                         name,
                         isBusiness,
                         avatarUrl,
                         rawInfo: client.info,
                         timestamp: Date.now()
                    })
               }).catch(e => logger.warn('Profile POST failed', { error: e }));

               // Список контактов
               const contacts = await client.getContacts();

               // Отфильтруем и сведём до нужного формата
               const simple = contacts.map(c => ({
                    id: c.id._serialized,   // например "77005556677@c.us"
                    phone: c.id.user,          // "77005556677"
                    name: c.pushname || c.shortName,
                    isBusiness: c.isBusiness     // булев
               }));
               fetch(`https://mxr.kz/wa/contacts/${userId}`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ contacts: simple, timestamp: Date.now() })
               }).catch(e => logger.warn('Contacts POST failed', { error: e }));
          });

          client.on('message', async msg => {
               const contact = await msg.getContact();

               fetch(`https://mxr.kz/wa/message/${userId}`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                         from: msg.from,                // id, например "77005556677@c.us"
                         phone: contact.id.user,         // "77005556677"
                         name: contact.pushname || contact.shortName,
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
app.get('/wa/qr-status/:userId', (req, res) => {
     const { userId } = req.params;
     const { lastQrDataUrl, isReady } = getOrCreateClient(userId);
     console.log('[QR HANDLER]', {
          params: req.params,
          hasClient: clients.has(userId),
          lastQrDataUrl, isReady
     });

     if (isReady) {
          return res.json({ ready: true });
     }
     if (!lastQrDataUrl) {
          return res.status(204).send();
     }
     res.json({ qr: lastQrDataUrl, ready: false });
});

// Проверка готовности
app.get('/wa/status/:userId', (req, res) => {
     const { isReady } = getOrCreateClient(req.params.userId);
     res.json({ ready: isReady });
});

// // Успех
app.get("/wa/success/:userId", (req, res) => {
     const { userId } = req.params;
     res.redirect(302, `https://mxr.kz/wa/success/${userId}`);
});

// Запускаем веб‑сервер
app.listen(PORT, '0.0.0.0', () => {
     logger.info(`WhatsApp-multi listening`);
});