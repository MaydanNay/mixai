const express = require('express');
const bodyParser = require('body-parser');
const cors = require('cors');
const fs = require('fs');
const path = require('path');
const qrcode = require('qrcode');
const winston = require('winston');
const fetch = require('node-fetch');
const { Client, LocalAuth, MessageMedia } = require('whatsapp-web.js');

const app = express();
app.use(express.json({ limit: '50mb' }));
app.use(express.urlencoded({ limit: '50mb', extended: true }));
app.use(cors({ origin: 'https://mxr.kz', credentials: true}));

const PORT = 8070;
const clients = new Map();
const DEFAULT_WA_BASE = '/app/wa_session';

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

// helper: безопасный POST на бекенд
async function postToBackend(url, payload) {
     try {
          const resp = await fetch(url, {
               method: 'POST',
               headers: { 'Content-Type': 'application/json' },
               body: JSON.stringify(payload)
          });
          if (!resp.ok) {
               logger.warn(`Backend POST ${url} returned ${resp.status}`);
          }
     } catch (e) {
          logger.warn(`Backend POST failed ${url}`, { error: e.message });
     }
}

const LOCK_FILES = ['SingletonLock', 'SingletonSocket', 'LOCK', 'lock'];
function removeLocks(sessionPath) {
     if (!fs.existsSync(sessionPath)) return;

     const walk = dir => {
     for (const file of fs.readdirSync(dir)) {
          const full = path.join(dir, file);
          if (fs.statSync(full).isDirectory()) {
               walk(full);
          } else if (/Singleton|LOCK|lock/i.test(file)) {
               try {
                    fs.unlinkSync(full);
                    logger.info(`Lock file удалён: ${full}`);
               } catch (err) {
                    logger.warn(`Не смог удалить ${full}: ${err.message}`);
               }
          }
     }
     };
     walk(sessionPath);
}


function getOrCreateClient(userId) {
     if (!clients.has(userId)) {
          const sessionDir = path.join(DEFAULT_WA_BASE, `session-${userId}`);
          const profileDir = path.join(DEFAULT_WA_BASE, `profile-${userId}`);
          fs.mkdirSync(sessionDir, { recursive: true });
          fs.mkdirSync(profileDir, { recursive: true });
          removeLocks(sessionDir);
          removeLocks(profileDir);

          const client = new Client({
               authStrategy: new LocalAuth({ clientId: userId, dataPath: DEFAULT_WA_BASE }),
               puppeteer: { 
                    executablePath: process.env.PUPPETEER_EXECUTABLE_PATH || '/usr/bin/chromium-browser',
                    headless: true,
                    args: [
                         '--no-sandbox',
                         '--disable-setuid-sandbox',
                         '--disable-dev-shm-usage',
                         '--no-first-run',
                         '--no-default-browser-check',
                         '--disable-extensions',
                         '--disable-background-networking',
                         '--disable-sync',
                         '--disable-gpu',
                         '--disable-software-rasterizer',
                         '--single-process',
                         '--no-zygote',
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
               postToBackend(`https://mxr.kz/wa/scan/${userId}`, { 
                         session, 
                         timestamp: Date.now() 
                    }
               );
          });

          client.on('auth_failure', msg => {
               logger.warn(`[${userId}] auth_failure: ${msg}`);
          });

          client.on('disconnected', reason => {
               logger.warn(`[${userId}] disconnected: ${reason}`);
               state.isReady = false;

               try { 
                    client.destroy(); 
               } catch(e) { 
                    /* ignore */ 
               }

               clients.delete(userId);
               setTimeout(() => {
                    try { 
                         getOrCreateClient(userId); 
                    } catch(e) { 
                         logger.warn('reinit error', { error: e.message, stack: e.stack });
                    }
               }, 5000);
          });

          client.on('change_state', stateX => {
               logger.info(`[${userId}] change_state: ${stateX}`);
          });

          client.on('ready', async () => {
               state.isReady = true;
               logger.info(`[${userId}] WhatsApp готов 🚀`);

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
                    logger.warn('Не удалось получить профиль/аватар', { error: e.message, stack: e.stack });
               }
               postToBackend(`https://mxr.kz/wa/profile/${userId}`, {
                    phone, 
                    name, 
                    isBusiness, 
                    avatarUrl, 
                    rawInfo: client.info, 
                    timestamp: Date.now()
               });

               // Список контактов
               try {
                    const contacts = await client.getContacts();
                    const simpleContacts = [];
                    const seenPhones = new Set();
                    for (const c of contacts) {
                         if (!c || !c.id) continue;
                         
                         // Пропускаем групповые контакты в списке контактов
                         if (String(c.id._serialized).endsWith('@g.us')) continue;

                         const phone = c.id.user;
                         if (!phone) continue;
                         const normPhone = String(phone).replace(/\D/g, '');

                         if (seenPhones.has(normPhone)) continue;
                         seenPhones.add(normPhone);

                         let avatar = null;
                         try {
                              avatar = await client.getProfilePicUrl(c.id._serialized).catch(() => null);
                         } catch(e) {
                              avatar = null;
                         }

                         simpleContacts.push({
                              id: c.id._serialized,
                              phone: normPhone,
                              raw_phone: phone,
                              name: c.pushname || c.shortName || null,
                              isBusiness: !!c.isBusiness,
                              avatarUrl: avatar,
                              raw: c
                         });
                    }
                    postToBackend(`https://mxr.kz/wa/contacts/${userId}`, { 
                         contacts: simpleContacts, 
                         timestamp: Date.now() 
                    });
               } catch (e) {
                   logger.warn('getContacts failed', { error: e.message, stack: e.stack });
               }
               
               // Список диалогов
               try {
                    const chats = await client.getChats();
                    const chatList = [];
                    const seen = new Set();
                    for (const ch of chats) {
                         if (!ch || !ch.id) continue;
                         const threadId = ch.id._serialized;
                         const isGroup = !!ch.isGroup;

                         // ключ дедупа: для групп - threadId, для личных - номер
                         const phoneKey = isGroup ? threadId : (ch.contact?.id?.user || threadId.split('@')[0]);
                         if (seen.has(phoneKey)) continue;
                         seen.add(phoneKey);

                         // Получим последнее сообщение (если нет - попытаемся загрузить 1)
                         let lastMsg = ch.lastMessage;
                         if (!lastMsg) {
                              try {
                                   const msgs = await ch.fetchMessages({ limit: 1 });
                                   if (msgs && msgs.length) lastMsg = msgs[msgs.length - 1];
                              } catch (e) { 
                                   /* ignore */ 
                              }
                         }

                         const last = lastMsg ? {
                              id: lastMsg.id ? (lastMsg.id._serialized || null) : null,
                              from: lastMsg.from || null,
                              author: lastMsg.author || null,
                              body: lastMsg.body || null,
                              timestamp: lastMsg.timestamp || null,
                              isFromMe: !!lastMsg.fromMe,
                              hasMedia: !!lastMsg.hasMedia
                         } : null;

                         chatList.push({
                              threadId,
                              isGroup,
                              name: ch.name || (ch.contact && (ch.contact.pushname || ch.contact.shortName)) || ch.formattedTitle || null,
                              phone: (!isGroup && ch.contact && ch.contact.id && ch.contact.id.user) ? ch.contact.id.user : null,
                              lastMessage: last,
                              unreadCount: ch.unreadCount || 0
                         });
                    }
                    postToBackend(`https://mxr.kz/wa/chats/${userId}`, { 
                         chats: chatList, 
                         timestamp: Date.now() 
                    });

                    // История диалога: для активных/последних N чатов собираем историю
                    const HISTORY_LIMIT_PER_CHAT = 100;
                    for (const ch of chatList.slice(0, 50)) {
                         try {
                              const chatObj = await client.getChatById(ch.threadId);
                              if (!chatObj) continue;
                              const msgs = await chatObj.fetchMessages({ limit: HISTORY_LIMIT_PER_CHAT });
                              const out = [];
                              const seenMsgIds = new Set();
                              for (const m of msgs) {
                                   const mid = m.id ? (m.id._serialized || null) : null;
                                   if (mid && seenMsgIds.has(mid)) continue;
                                   if (mid) seenMsgIds.add(mid);
                                   out.push({
                                        id: mid,
                                        from: m.from || null,
                                        author: m.author || null,
                                        body: m.body || null,
                                        timestamp: m.timestamp || null,
                                        isFromMe: !!m.fromMe,
                                        hasMedia: !!m.hasMedia,
                                        // attachments: может быть обработано позже на бекенде
                                   });
                              }
                              if (out.length) {
                                   postToBackend(`https://mxr.kz/wa/history/${userId}`, {
                                        threadId: ch.threadId,
                                        customer_id: ch.phone || ch.threadId,
                                        messages: out,
                                        timestamp: Date.now()
                                   });
                              }
                         } catch (e) {
                              logger.warn(`Failed fetch history for ${ch.threadId}`, e.message || e);
                         }
                    }
               } catch (e) {
                   logger.warn('getChats failed', { error: e.message, stack: e.stack });
               }
          });

          client.on('message', async msg => {
               logger.info(`[${msg.from}] Новое сообщение: ${msg.body}`);
               try {
                    let mediaData = null;
                    if (msg.hasMedia) {
                         const media = await msg.downloadMedia();
                         mediaData = {
                              mimetype: media.mimetype,
                              filename: msg.id.id + '.' + media.mimetype.split('/')[1],
                              data: media.data,
                         };
                    }

                    const contact = await msg.getContact();
                    await postToBackend(`https://mxr.kz/wa/message/${userId}`, {
                         id: msg.id ? (msg.id._serialized || null) : null,
                         from: msg.from,
                         phone: contact ? contact.id.user : null,
                         name: contact ? (contact.pushname || contact.shortName) : null,
                         body: msg.body,
                         media: mediaData,
                         timestamp: msg.timestamp,
                         isGroup: msg.from && String(msg.from).endsWith('@g.us'),
                         isFromMe: !!msg.fromMe
                    });
               } catch (e) {
                    logger.warn('message handler failed', { error: e.message, stack: e.stack });
               }
          });
          
          // Инициализируем client
          client.initialize();
     }
     return clients.get(userId);
}

(async function restoreSessions(){
    const BASE = DEFAULT_WA_BASE;
    try {
        if (!fs.existsSync(BASE)) return;

        const dirs = fs.readdirSync(BASE, { withFileTypes: true })
            .filter(d => d.isDirectory())
            .map(d => d.name)
            .filter(name => !name.startsWith('profile-'));

        const uids = dirs.map(name =>
            name.startsWith('session-') ? name.slice('session-'.length) : name
        );

        await Promise.all(
            uids.map((uid, idx) =>
                new Promise(resolve => {
                    setTimeout(() => {
                        try {
                            const sessionDir = path.join(BASE, `session-${uid}`);
                            const profileDir = path.join(BASE, `profile-${uid}`);
                            removeLocks(sessionDir);
                            removeLocks(profileDir);
                            getOrCreateClient(uid);
                            logger.info(`[startup] reinit wa session: ${uid}`);
                        } catch (e) {
                            logger.warn(`[startup] failed init ${uid}`, { error: e.message, stack: e.stack });
                        }
                        resolve();
                    }, idx * 2000);
                })
            )
        );

    } catch (e) {
        logger.warn('[startup] restoreSessions failed', { error: e.message, stack: e.stack });
    }
})();


// REST API для отправки сообщений
app.post('/wa/send', async (req, res) => {
     try {
          logger.info('[wa/send] payload keys=%j', Object.keys(req.body));

          const { userId, number, message, image_url, media_type, filename } = req.body;
          if (!userId || !number || (!message && !image_url)) {
               return res.status(400).json({ error: 'userId, number и message обязательны' });
          }
          
          const state = clients.get(userId);
          logger.info('[wa/send] state for userId=%s exist=%s isReady=%s', userId, !!state, state ? state.isReady : false);

          if (!state || !state.client) {
               return res.status(404).json({ error: 'Клиент не инициализирован' });
          }
          if (!state.isReady) {
               return res.status(409).json({ error: 'WA client not ready' });
          }
          const chatId = number + '@c.us';

          if (image_url) {
               try {
                    // Скачиваем
                    const media = await MessageMedia.fromUrl(image_url);

                    // Определяем имя файла: приоритет - переданный filename, иначе - basename из URL
                    let filenameToUse = filename;
                    if (!filenameToUse) {
                         try {
                              const urlPath = new URL(image_url).pathname;
                              filenameToUse = decodeURIComponent(path.basename(urlPath)) || `file_${Date.now()}`;
                         } catch (e) {
                              filenameToUse = `file_${Date.now()}`;
                         }
                    }
                    // sanitize filename: убрать пробелы/спецсимволы и ограничить длину
                    filenameToUse = filenameToUse.replace(/[<>:"/\\|?*\x00-\x1F]/g, '_').trim();
                    if (filenameToUse.length > 80) filenameToUse = filenameToUse.slice(0, 80);

                    // Создаём новый MessageMedia с именем файла (3-й аргумент)
                    const namedMedia = new MessageMedia(media.mimetype, media.data, filenameToUse);

                    const opts = {};
                    const mimetype = namedMedia && namedMedia.mimetype ? namedMedia.mimetype : '';
                    if (media_type === 'document' || (!mimetype.startsWith('image') && !mimetype.startsWith('video'))) {
                         opts.sendMediaAsDocument = true;
                    }

                    // подпись: если есть текст — используем его, иначе — показываем имя файла
                    const caption = message ? message : undefined;
                    const sendOptions = { ...opts };
                    if (caption) sendOptions.caption = caption;

                    await state.client.sendMessage(chatId, namedMedia, sendOptions);
                    
                    return res.json({ status: 'ok', number, message, image_url, filename: filenameToUse });
               } catch (err) {
                    logger.warn('send media failed', { error: err.message, stack: err.stack });
                    return res.status(500).json({ error: 'Ошибка при отправке медиа', detail: err.message });
               }
          } else {
               await state.client.sendMessage(chatId, message);
               return res.json({ status: 'ok', number, message });
          }
     } catch (err) {
          logger.warn('send failed', { error: err.message, stack: err.stack });
          return res.status(500).json({ error: 'Ошибка при отправке', detail: err.message });
     }
});


// INTERNAL cleanup endpoint - вызывается бэкендом
app.post('/wa/internal/cleanup', express.json(), async (req, res) => {
     const token = req.header('x-internal-token');
     if (token !== "maydan2000223") {
          return res.status(401).json({ error: 'unauthorized' });
     }

     const { business_id, service } = req.body || {};
     const userId = String(business_id || '');
     if (!userId) return res.status(400).json({ error: 'business_id required' });

     const SESSION_DIR = path.join(DEFAULT_WA_BASE, `session-${userId}`);
     const PROFILE_DIR = path.join(DEFAULT_WA_BASE, `profile-${userId}`);

     try {
          const state = clients.get(userId);
          if (state && state.client) {
               try { if (typeof state.client.logout === 'function') await state.client.logout(); } catch(e){ logger.warn('logout failed', e.message); }
               try { await state.client.destroy(); } catch(e){ logger.warn('destroy failed', e.message); }
               clients.delete(userId);
          }

          try { removeLocks(SESSION_DIR); removeLocks(PROFILE_DIR); } catch(e){ /* ignore */ }
          for (const dir of [SESSION_DIR, PROFILE_DIR]) {
               if (fs.existsSync(dir)) {
                    try { fs.rmSync(dir, { recursive: true, force: true }); logger.info(`Removed ${dir}`); }
                    catch(e){ logger.warn(`rm failed ${dir}`, e.message); }
               }
          }

          return res.json({ status: 'ok' });
     } catch (e) {
          logger.error('internal cleanup error', e);
          return res.status(500).json({ error: 'cleanup_failed' });
     }
});

// Отдаём HTML с QR-кодом для конкретного пользователя
app.get('/wa/qr-status/:userId', (req, res) => {
     const { userId } = req.params;
     const { lastQrDataUrl, isReady } = getOrCreateClient(userId);

     if (isReady) return res.json({ ready: true });
     if (!lastQrDataUrl) return res.status(204).send();
     res.json({ qr: lastQrDataUrl, ready: false });
});

// Проверка готовности
app.get('/wa/status/:userId', (req, res) => {
     const { isReady } = getOrCreateClient(req.params.userId);
     res.json({ ready: isReady });
});

// Успех
app.get("/wa/success/:userId", (req, res) => {
     const { userId } = req.params;
     res.redirect(302, `https://mxr.kz/wa/success/${userId}`);
});

app.post('/wa/init/:userId', async (req, res) => {
     const { userId } = req.params;
     try {
          // инициализирует client и попытается восстановить сессию
          getOrCreateClient(userId); 
          return res.json({ status: 'ok' });
     } catch (e) {
          logger.warn('init failed', { error: e.message, stack: e.stack });
          return res.status(500).json({ status: 'error' });
     }
});

// Запускаем веб‑сервер
app.listen(PORT, '0.0.0.0', () => {
     logger.info('WhatsApp запустился успешно');
     // try { 
     //      logger.info('wa_session content: ' + fs.readdirSync('/app/wa_session').join(',')); 
     // } catch(e) {}
});