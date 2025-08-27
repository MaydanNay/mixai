const express = require('express');
const cors = require('cors');
const fs = require('fs');
const path = require('path');
const qrcode = require('qrcode');
const winston = require('winston');
const fetch = require('node-fetch');
const { Client, LocalAuth, MessageMedia } = require('whatsapp-web.js');

const NODE_UID = (typeof process.getuid === 'function') ? process.getuid() : 1000;
const INTERNAL_WA_SECRET = process.env.INTERNAL_WA_SECRET || "maydan2000223";

const app = express();
app.use(express.json({ limit: '50mb' }));
app.use(express.urlencoded({ limit: '50mb', extended: true }));
app.use(cors({ origin: 'https://mxr.kz', credentials: true}));

const PORT = 8070;
const clients = new Map();
const DEFAULT_WA_BASE = '/app/wa_session';

const UPLOADS_DIR = process.env.WA_UPLOADS_DIR || '/app/.uploads/business';
if (!fs.existsSync(UPLOADS_DIR)) fs.mkdirSync(UPLOADS_DIR, { recursive: true });
app.use('/wa_uploads', express.static(UPLOADS_DIR));


async function tryPostWithRetry(userId, path, payload, attempts = 5) {
     for (let i = 1; i <= attempts; i++) {
          try {
               const resp = await postToBackend(path, payload);
               if (resp && resp.ok) return resp;
               logger.warn(`[${userId}] post ${path} bad status ${resp ? resp.status : 'noresp'} (attempt ${i})`);
          } catch (e) {
               logger.warn(`[${userId}] post ${path} error (attempt ${i}): ${e.message}`);
          }
          await sleep(1500 * i);
     }
     throw new Error(`post_failed ${path}`);
}

// Фоновая задача: сохраняем сессию и загружаем профиль/контакты/чаты/историю
async function backgroundLoad(state, client, userId) {
     if (state.destroyed || state._backgroundDone) return;

     try {
          // ПРОФИЛЬ
          if (!state._profilePosted) {
               const wid = client?.info?.wid?._serialized;
               if (!wid) {
                    logger.warn(`[${userId}] no wid on backgroundLoad (skip profile/contacts/chats)`);
                    return;
               }
               const phone = wid.split('@')[0] || null;
               const name = client?.info?.pushname || null;

               let isBusiness = false, avatarUrl = null;
               try {
                    const me = await client.getContactById(wid).catch(()=>null);
                    isBusiness = !!(me && me.isBusiness);
                    avatarUrl = await client.getProfilePicUrl(wid).catch(()=>null);
               } catch (_) {}

               if (phone) {
                    await tryPostWithRetry(userId, `/wa/profile/${userId}`, {
                         phone, name, isBusiness, avatarUrl, rawInfo: client.info, timestamp: Date.now()
                    }).then(() => {
                         state._profilePosted = true;
                    }).catch(e => logger.warn(`[${userId}] /wa/profile failed: ${e.message}`));
               } else {
                    logger.warn(`[${userId}] skip /wa/profile: phone is null`);
               }
          } else {
               logger.info(`[${userId}] backgroundLoad: profile already posted, skipping profile step`);
          }

          if (state.destroyed) return;

          // КОНТАКТЫ
          try {
               const contacts = await client.getContacts();
               const simple = [];
               const seen = new Set();
               for (const c of contacts || []) {
               if (!c?.id) continue;
               if (String(c.id._serialized).endsWith('@g.us')) continue;
               const raw = c.id.user;
               if (!raw) continue;
               const norm = String(raw).replace(/\D/g,'');
               if (seen.has(norm)) continue;
               seen.add(norm);
               let avatar = null;
               try { avatar = await client.getProfilePicUrl(c.id._serialized).catch(()=>null); } catch(_) {}
               simple.push({
                    id: c.id._serialized, phone: norm, raw_phone: raw,
                    name: c.pushname || c.shortName || null,
                    isBusiness: !!c.isBusiness, avatarUrl: avatar, raw: c
               });
               }
               if (simple.length) {
               await tryPostWithRetry(userId, `/wa/contacts/${userId}`, { contacts: simple, timestamp: Date.now() })
                    .catch(e => logger.warn(`[${userId}] /wa/contacts final failure: ${e.message}`));
               }
          } catch (e) {
               logger.warn(`[${userId}] contacts load failed: ${e.message}`);
          }

          if (state.destroyed) return;

          // ЧАТЫ + ЛЁГКАЯ ИСТОРИЯ
          try {
               const chats = await client.getChats();
               const chatList = [];
               const seen = new Set();

               for (const ch of chats || []) {
               if (!ch?.id) continue;
               const threadId = ch.id._serialized;
               const isGroup = !!ch.isGroup;
               const phoneKey = isGroup ? threadId : (ch.contact?.id?.user || threadId.split('@')[0]);
               if (seen.has(phoneKey)) continue;
               seen.add(phoneKey);
               chatList.push({
                    threadId, isGroup,
                    name: ch.name || ch.contact?.pushname || ch.contact?.shortName || ch.formattedTitle || null,
                    phone: (!isGroup && ch.contact?.id?.user) ? ch.contact.id.user : null,
                    lastMessage: ch.lastMessage ? { body: ch.lastMessage.body, timestamp: ch.lastMessage.timestamp } : null,
                    unreadCount: ch.unreadCount || 0
               });
               }

               if (chatList.length) {
               await tryPostWithRetry(userId, `/wa/chats/${userId}`, { chats: chatList, timestamp: Date.now() })
                    .catch(e => logger.warn(`[${userId}] /wa/chats failed: ${e.message}`));
               }

               const HISTORY_LIMIT_PER_CHAT = 50;
               for (const ch of chatList.slice(0, 20)) {
               if (state.destroyed) break;
               try {
                    const chatObj = await client.getChatById(ch.threadId);
                    if (!chatObj) continue;
                    const msgs = await chatObj.fetchMessages({ limit: HISTORY_LIMIT_PER_CHAT });
                    const out = [];
                    const seenMsg = new Set();
                    for (const m of msgs || []) {
                    const mid = m.id ? (m.id._serialized || null) : null;
                    if (mid && seenMsg.has(mid)) continue;
                    if (mid) seenMsg.add(mid);
                    out.push({
                    id: mid, from: m.from || null, author: m.author || null,
                    body: m.body || null, timestamp: m.timestamp || null,
                    isFromMe: !!m.fromMe, hasMedia: !!m.hasMedia
                    });
                    }
                    if (out.length) {
                    await tryPostWithRetry(userId, `/wa/history/${userId}`, {
                    threadId: ch.threadId, customer_id: ch.phone || ch.threadId,
                    messages: out, timestamp: Date.now()
                    }).catch(e => logger.warn(`[${userId}] /wa/history for ${ch.threadId} failed: ${e.message}`));
                    }
               } catch (e) {
                    logger.warn(`[${userId}] fetch history failed for ${ch.threadId}: ${e.message}`);
               }
               }
          } catch (e) {
               logger.warn(`[${userId}] chats/history load failed: ${e.message}`);
          }
     } catch (e) {
          logger.warn(`[${userId}] backgroundLoad top-level error: ${e.message}`);
     } finally {
          state._backgroundDone = true;
     }
}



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

// Безопасный POST на бекенд
const BACKEND_BASE = process.env.BACKEND_BASE_URL || 'http://app:8080';
async function postToBackend(pathOrUrl, payload) {
     const url = pathOrUrl.startsWith('http') ? pathOrUrl : `${BACKEND_BASE}${pathOrUrl}`;
     try {
          const resp = await fetch(url, {
               method: 'POST',
               headers: { 
                    'Content-Type': 'application/json',
                    'x-internal-token': INTERNAL_WA_SECRET
               },
               body: JSON.stringify(payload)
          });

          const text = await resp.text().catch(()=>'<no body>');
          if (!resp.ok) {
               logger.warn(`Backend POST ${url} returned ${resp.status} ${text}`);
          } else {
               logger.info(`Backend POST ${url} ok (${resp.status})`);
          }
          return resp;
     } catch (e) {
          logger.warn(`Backend POST failed ${url}`, { error: e.message });
          throw e;
     }
}

const { exec } = require('child_process');
function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

function execAsync(cmd, opts = {}) {
     return new Promise(resolve => {
          exec(cmd, opts, (err, stdout, stderr) => {
               resolve({ err, stdout: stdout ? String(stdout) : '', stderr: stderr ? String(stderr) : '' });
          });
     });
}

// Попытка аккуратно завершить процессы Chromium
async function killChromiumProcesses(logger) {
     try {
          let res = await execAsync(`pgrep -u ${NODE_UID} -f chromium | xargs -r kill -9 || true`);
          if (!res.err) { logger && logger.info(`pkill -u ${NODE_UID} -f chromium executed`); }
     } catch (e) { 
          logger && logger.warn('pkill attempt failed', e && e.message); 
     }
     await sleep(250);

     // 2) попробуем pgrep + xargs kill (если available)
     try {
          let res = await execAsync(`pgrep -u ${NODE_UID} -f chromium | xargs -r kill -9 || true`);
          if (res && res.stdout) logger && logger.info('pgrep|xargs result: ' + res.stdout.trim());
     } catch (e) {
          logger && logger.warn('pgrep/xargs attempt failed', e && e.message);
     }

     // 3) как fallback: попытка `ps` + awk (если доступно)
     try {
          let res = await execAsync("ps aux | grep -i '[c]hrom' | awk '{print $2}' | xargs -r kill -9 || true");
          if (res && res.stdout) logger && logger.info('ps|awk result: ' + res.stdout.trim());
     } catch (e) {
          logger && logger.warn('ps|awk attempt failed', e && e.message);
     }
     await sleep(250);
}

function removeLocks(sessionDir) {
     if (!fs.existsSync(sessionDir)) return;

     const walk = dir => {
          let entries;
          try {
               entries = fs.readdirSync(dir);
          } catch (e) {
               if (e && e.code === 'ENOENT') return;
               logger.warn(`readdirSync failed for ${dir}`, { error: e && e.message });
               return;
          }
          for (const file of entries) {
               const full = path.join(dir, file);
               let stats;
               try {
                    stats = fs.statSync(full);
               } catch (err) {
                    if (err && err.code === 'ENOENT') continue;
                    logger.warn(`statSync failed for ${full}`, { error: err && err.message });
                    continue;
               }

               if (stats.isDirectory()) {
                    walk(full);
               } else if (/Singleton|LOCK|lock/i.test(file)) {
                    try {
                         fs.unlinkSync(full);
                         logger.info(`Lock file удалён: ${full}`);
                    } catch (err) {
                         if (err && err.code !== 'ENOENT') {
                         logger.warn(`Не смог удалить ${full}: ${err.message}`);
                         }
                    }
               }
          }
     };

     try {
          walk(sessionDir);
     } catch (e) {
          logger.warn(`removeLocks top-level error for ${sessionDir}`, { error: e && e.message });
     }
}

function getOrCreateClient(userId) {
     let realId = String(userId || '');
     while (realId.startsWith('session-') || realId.startsWith('profile-') || realId.startsWith('puppeteer-profile-')) {
          realId = realId.replace(/^session-/, '').replace(/^profile-/, '').replace(/^puppeteer-profile-/, '');
     }
     userId = realId || String(userId);

     if (!clients.has(userId)) {
          const sessionDir = path.join(DEFAULT_WA_BASE, `session-${userId}`);
          const profileDir = path.join(DEFAULT_WA_BASE, `profile-${userId}`);
          const puppeteerDir = path.join(DEFAULT_WA_BASE, `puppeteer-profile-${userId}`);

          // Создаём каталоги
          try { fs.mkdirSync(sessionDir, { recursive: true }); } catch(e) { logger.warn('mkdir sessionDir failed', e.message); }
          try { fs.mkdirSync(profileDir, { recursive: true }); } catch(e) { logger.warn('mkdir profileDir failed', e.message); }
          try { fs.mkdirSync(puppeteerDir, { recursive: true }); } catch(e) { logger.warn('mkdir puppeteerDir failed', e.message); }

          removeLocks(sessionDir);
          removeLocks(profileDir);
          removeLocks(puppeteerDir);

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
                         '--disable-software-rasterizer'
                    ]
               }
          });
          const state = { 
               client, 
               lastQrDataUrl: null, 
               uiReady: false,
               isAuthenticated: false,
               sessionDir, profileDir, puppeteerDir,
               _backgroundStarted: false,
               _backgroundDone: false,
               destroyed: false
          };
          clients.set(userId, state);
          
          // Когда приходит QR
          client.on('qr', qr => {
               qrcode.toDataURL(qr).then(url => state.lastQrDataUrl = url);
          });

          // После сканирования
          client.on('authenticated', (session) => {
               state.lastQrDataUrl = null;
               state.isAuthenticated = true;
               state.uiReady = true;
               logger.info(`[${userId}] authenticated -> quick ready`);

               tryPostWithRetry(userId, `/wa/scan/${userId}`, { session: session ?? null, timestamp: Date.now() })
                    .then(() => logger.info(`[${userId}] /wa/scan posted`))
                    .catch(e => logger.warn(`[${userId}] /wa/scan failed: ${e.message}`));

               (async () => {
                    try {
                         const MAX_MS = 5000;
                         const INTERVAL_MS = 300;
                         let waited = 0;
                         let wid = client?.info?.wid?._serialized || null;

                         while (!wid && waited < MAX_MS && !state.destroyed) {
                              await sleep(INTERVAL_MS);
                              waited += INTERVAL_MS;
                              wid = client?.info?.wid?._serialized || null;
                         }

                         if (!wid) {
                              logger.warn(`[${userId}] quick profile: no wid available yet`);
                              return;
                         }
                         const phone = String(wid).split('@')[0] || null;
                         const name = client?.info?.pushname || null;

                         let isBusiness = false, avatarUrl = null;
                         try {
                              const me = await client.getContactById(wid).catch(()=>null);
                              isBusiness = !!(me && me.isBusiness);
                              avatarUrl = await client.getProfilePicUrl(wid).catch(()=>null);
                         } catch (e) {
                              logger.warn(`[${userId}] getContact/getProfilePic failed: ${e && e.message}`);
                         }
                         
                         const payload = { phone, name, isBusiness, avatarUrl, rawInfo: client.info, timestamp: Date.now() };
                         logger.info(`[${userId}] quick profile payload preview`, { phone, name, hasAvatar: !!avatarUrl });

                         await tryPostWithRetry(userId, `/wa/profile/${userId}`, payload)
                              .then(() => {
                                   logger.info(`[${userId}] quick /wa/profile posted`);
                                   try { state._profilePosted = true; } catch(e) {}
                              })
                              .catch(e => logger.warn(`[${userId}] quick /wa/profile failed after retries: ${e.message}`));
                    } catch (e) {
                         logger.warn(`[${userId}] quick profile post top-level error: ${e && e.message}`);
                    }
               })();
          });


          client.on('auth_failure', msg => {
               logger.warn(`[${userId}] auth_failure: ${msg}`);
          });

          client.on('disconnected', async reason => {
               logger.warn(`[${userId}] disconnected: ${reason}`);
               state.destroyed = true;
               state.uiReady = false;
               try { await client.destroy(); } catch(e) { /* ignore */ }
               clients.delete(userId);
               setTimeout(() => {
                    try { getOrCreateClient(userId); 
                    } catch(e) { logger.warn('reinit error', { error: e.message, stack: e.stack }); }
               }, 5000);
          });

          client.on('change_state', stateX => {
               logger.info(`[${userId}] change_state: ${stateX}`);
          });

          client.on('ready', async () => {
               if (state.destroyed || state._backgroundStarted) return;
               state._backgroundStarted = true;
               state.uiReady = true;
               state.ready = true;

               logger.info(`[${userId}] ready -> start background load`);
               backgroundLoad(state, client, userId);
          });

          client.on('message', async msg => {
               if (!msg.body && !msg.hasMedia) return;
               logger.info(`[${msg.from}] Новое сообщение: ${msg.body}`);

               try {
                    const contact = await msg.getContact().catch(() => null);
                    let mediaPayload = null;

                    if (msg.hasMedia) {
                         try {
                              const media = await msg.downloadMedia();
                              const ext = (media.mimetype && media.mimetype.split('/')[1]) ? media.mimetype.split('/')[1].split('+')[0] : 'bin';
                              const idPart = (msg.id && (msg.id._serialized || msg.id.id)) ? (msg.id._serialized || msg.id.id) : Date.now();
                              const filename = `${Date.now()}-${idPart}.${ext}`;
                              mediaPayload = {
                                   mimetype: media.mimetype,
                                   filename,
                                   data: media.data,
                              };
                         } catch (e) {logger.warn('media download failed', { error: e.message });}
                    }

                    // Попытка сериализовать полезные поля raw
                    let raw = {};
                    try {
                         for (const k of Object.getOwnPropertyNames(msg)) {
                              try { raw[k] = msg[k]; } catch(e){ raw[k] = String(msg[k]); }
                         }
                    } catch(e){ raw = { note: 'raw copy failed' }; }

                    const contactPhone = contact ? contact.id.user : null;
                    await postToBackend(`/wa/message/${userId}`, {
                         id: msg.id ? (msg.id._serialized || null) : null,
                         from: msg.from,
                         phone: contactPhone,
                         name: contact ? (contact.pushname || contact.shortName) : null,
                         type: msg.type || null,
                         body: msg.body || null,
                         hasMedia: !!msg.hasMedia,
                         media: mediaPayload,
                         timestamp: msg.timestamp,
                         isGroup: msg.from && String(msg.from).endsWith('@g.us'),
                         isFromMe: !!msg.fromMe,
                         raw: raw || {}
                    })
                    .then(() => logger.info(`[${userId}] backend /wa/message ok`))
                    .catch(e => logger.warn(`[${userId}] backend /wa/message failed`, { error: e && e.message }));
               } catch (e) { logger.error('message handler failed', { error: e.message, stack: e.stack, msg }); }
          });
          client.initialize();
     }
     return clients.get(userId);
}

(async function restoreSessions(){
     try {
          if (!fs.existsSync(DEFAULT_WA_BASE)) return;

          const dirs = fs.readdirSync(DEFAULT_WA_BASE, { withFileTypes: true })
               .filter(d => d.isDirectory())
               .map(d => d.name)
               .filter(name => name.startsWith('session-'));
          const uids = dirs.map(name => name.slice('session-'.length));

          await Promise.all(
               uids.map((uid, idx) =>
                    new Promise(resolve => {
                         setTimeout(() => {
                              try {
                                   const sessionDir = path.join(DEFAULT_WA_BASE, `session-${uid}`);
                                   const profileDir = path.join(DEFAULT_WA_BASE, `profile-${uid}`);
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
          if (!state || !state.client) return res.status(404).json({ error: 'Клиент не инициализирован' });
          if (!state._backgroundDone) return res.status(409).json({ error: 'WA client not fully ready' });
          
          const chatId = number + '@c.us';

          if (image_url) {
               try {
                    const opts = {};
                    const media = await MessageMedia.fromUrl(image_url, { filename });
                    const mimetype = media && media.mimetype ? media.mimetype : '';
                    
                    if (media_type === 'document' || (!mimetype.startsWith('image') && !mimetype.startsWith('video'))) {
                         opts.sendMediaAsDocument = true;
                    }

                    await state.client.sendMessage(chatId, media, { caption: message || '', filename, ...opts });
                    return res.json({ status: 'ok', number, message, image_url });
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
     if (token !== INTERNAL_WA_SECRET) return res.status(401).json({ error: 'unauthorized' });

     const { business_id, service } = req.body || {};
     const userId = String(business_id || '');
     if (!userId) return res.status(400).json({ error: 'business_id required' });

     const sessionDir = path.join(DEFAULT_WA_BASE, `session-${userId}`);
     const profileDir = path.join(DEFAULT_WA_BASE, `profile-${userId}`);
     const puppeteerDir = path.join(DEFAULT_WA_BASE, `puppeteer-profile-${userId}`);
     const DEFAULT_LOCK = path.join(sessionDir, 'Default', 'SingletonLock');

     try {
          const state = clients.get(userId);
          if (state && state.client) {
               try { 
                    if (typeof state.client.logout === 'function') {
                         await state.client.logout(); 
                         logger.info(`[cleanup] logout() called for ${userId}`);
                    }
               } catch(e){ logger.warn(`[cleanup] logout failed for ${userId}`, e && e.message); }

               try { 
                    if (state) state.destroyed = true;
                    await state.client.destroy();
                    logger.info(`[cleanup] client.destroy() called for ${userId}`);
               } catch(e){ logger.warn(`[cleanup] destroy failed for ${userId}`, e && e.message); }

               // Удаляем клиента из памяти
               clients.delete(userId);
          }

          // Удаляем lock-файлы рекурсивно
          try { removeLocks(sessionDir); removeLocks(profileDir); removeLocks(puppeteerDir); } catch(_) {}
          
          // Подождём немного, чтобы процессы успели корректно завершиться
          await sleep(500);

          // проверим - остались ли lock-файлы или файлы в папках; если да - попробуем убить процессы chromium
          let needExtraKill = false;
          try {
          if (fs.existsSync(sessionDir)) {
               const files = fs.readdirSync(sessionDir);
               if (files && files.length) {
                    needExtraKill = true;
               }
          }
          } catch (e) { needExtraKill = true; }

          if (needExtraKill) {
               logger.info('[cleanup] Attempting to kill leftover Chromium processes for user ' + userId);
               try {
                    await killChromiumProcesses(logger);
               } catch (e) { logger.warn('[cleanup] killChromiumProcesses failed', e && e.message); }
               
               // подождём ещё немного и попробуем удалить lock-и/каталоги ещё раз
               await sleep(400);
               try { removeLocks(sessionDir); removeLocks(profileDir); removeLocks(puppeteerDir); } catch(_) {}
          }

          // Безопасно удаляем каталоги
          for (const dir of [sessionDir, profileDir, puppeteerDir]) {
               if (fs.existsSync(dir)) {
                    try {
                         fs.rmSync(dir, { recursive: true, force: true });
                         logger.info(`Removed ${dir}`);
                    } catch (e) {
                         logger.warn(`rm failed ${dir}`, e.message);
                    }
               }
          }

          if (fs.existsSync(DEFAULT_LOCK)) try { fs.unlinkSync(DEFAULT_LOCK); } catch(e) {}

          return res.json({ status: 'ok' });
     } catch (e) {
          logger.warn('cleanup internal extra failed', { error: e && e.message });
          return res.status(500).json({ error: 'cleanup_failed' });
     }
});

// Отдаём HTML с QR-кодом для конкретного пользователя
app.get('/wa/qr-status/:userId', (req, res) => {
     const { userId } = req.params;
     try {
          const state = getOrCreateClient(userId);
          if (!state) return res.status(500).json({ error: 'failed_init' });
          if (state.uiReady) return res.json({ uiReady: true, ready: !!state._backgroundDone, authenticated: !!state.isAuthenticated });
          if (state.isAuthenticated) return res.json({ authenticated: true, ready: !!state._backgroundDone });
          if (state.lastQrDataUrl) return res.json({ qr: state.lastQrDataUrl, ready: false });
          return res.status(204).send();
     } catch (e) {
          logger.error('qr-status error', { error: e && e.message, stack: e && e.stack });
          return res.status(500).json({ error: 'internal_error' });
     }
});

// Проверка готовности
app.get('/wa/status/:userId', (req, res) => {
     const state = getOrCreateClient(req.params.userId);
     res.json({ 
          uiReady: !!state.uiReady,
          ready: !!state._backgroundDone, 
          authenticated: !!state.isAuthenticated 
     });
});

// Успех
app.get("/wa/success/:userId", (req, res) => {
     const { userId } = req.params;
     res.redirect(302, `https://mxr.kz/wa/success/${userId}`);
});

app.post('/wa/init/:userId', async (req, res) => {
     const { userId } = req.params;
     try {
          getOrCreateClient(userId); 
          return res.json({ status: 'ok' });
     } catch (e) {
          logger.warn('init failed', { error: e.message, stack: e.stack });
          return res.status(500).json({ status: 'error' });
     }
});

// Запускаем веб‑сервер
// --- graceful shutdown ---
const SHUTDOWN_TIMEOUT = 10_000; // ms

async function safeDestroyClient(state, userId) {
  if (!state) return;
  try {
    state.destroyed = true;
    if (state.client && typeof state.client.logout === 'function') {
      try { await state.client.logout(); } catch (_) {}
    }
    if (state.client && typeof state.client.destroy === 'function') {
      await state.client.destroy();
    }
    logger.info(`[shutdown] destroyed client ${userId}`);
  } catch (err) {
    logger.warn(`[shutdown] destroy failed for ${userId}`, { error: err && err.message });
  }
}

async function destroyAllClients() {
  const tasks = [];
  for (const [userId, state] of clients.entries()) {
    tasks.push(safeDestroyClient(state, userId));
  }
  // не ждём вечно
  await Promise.race([ Promise.all(tasks), new Promise(r => setTimeout(r, 4000)) ]);
  clients.clear();
}

// сохраните ссылку на сервер при старте
const server = app.listen(PORT, '0.0.0.0', () => {
  logger.info('WhatsApp запустился успешно');
});

// обработка сигналов
let shuttingDown = false;
async function shutdown(signal) {
  if (shuttingDown) return;
  shuttingDown = true;
  logger.info(`[shutdown] signal=${signal} - shutting down`);

  // Закрываем HTTP сервер (не принимает новые соединения)
  try {
    await new Promise((resolve) => server.close(() => resolve()));
    logger.info('[shutdown] HTTP server closed');
  } catch (e) {
    logger.warn('[shutdown] server.close failed', { error: e && e.message });
  }

  // Уничтожаем клиентов (await с таймаутом)
  await destroyAllClients();

  // Попытка убить оставшиеся chromium (быстрый вызов)
  try { await killChromiumProcesses(logger); } catch (e) { /* ignore */ }

  // Завершаем процесс
  setTimeout(() => {
    logger.info('[shutdown] exiting now');
    process.exit(0);
  }, 100);
  // на случай, если exit не вызвалась
  setTimeout(() => process.exit(1), SHUTDOWN_TIMEOUT + 2000);
}

process.on('SIGINT', () => shutdown('SIGINT'));
process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGQUIT', () => shutdown('SIGQUIT'));

// опционально логировать необработанные ошибки и тоже пытаться корректно завершиться
process.on('unhandledRejection', (reason) => {
  logger.error('unhandledRejection', { reason });
});
process.on('uncaughtException', (err) => {
  logger.error('uncaughtException', { error: err && err.stack || err });
  // пробуем аккуратно завершить
  shutdown('uncaughtException');
});









// app.listen(PORT, '0.0.0.0', () => {
//      logger.info('WhatsApp запустился успешно');
//      // try { 
//      //      logger.info('wa_session content: ' + fs.readdirSync('/app/wa_session').join(',')); 
//      // } catch(e) {}
// });
          // client.on('ready', async () => {
          //      if (state.destroyed || state._backgroundStarted) return;
          //      state._backgroundStarted = true;
          //      logger.info(`[${userId}] ready -> start background load`);
          //      state.uiReady = true;
          //      backgroundLoad(state, client, userId); 

          //      if (state._backgroundDone) {
          //           logger.info(`[${userId}] ready: heavy work already done by backgroundDone`);
          //           return;
          //      }

          //      if (state._readyTimer) { clearTimeout(state._readyTimer); state._readyTimer = null; }
          //      state.uiReady = true;
          //      logger.info(`[${userId}] WhatsApp готов 🚀`);

          //      // Номер и имя текущего аккаунта
          //      const wid = client.info?.wid?._serialized || null;
          //      if (!wid) { logger.warn("Client is ready but no WhatsApp ID (wid) was received"); return; }

          //      const phone = wid.split('@')[0];
          //      const name = client.info.pushname;
          //      let isBusiness = false;
          //      let avatarUrl = null;

          //      try {
          //           const meContact = await client.getContactById(wid);
          //           isBusiness = !!(meContact && meContact.isBusiness);
          //           avatarUrl = await client.getProfilePicUrl(wid).catch(() => null);
          //      } catch (e) { 
          //           logger.warn('Не удалось получить профиль/аватар', { error: e.message, stack: e.stack }); 
          //      }
          //      postToBackend(`/wa/profile/${userId}`, {
          //           phone, 
          //           name, 
          //           isBusiness, 
          //           avatarUrl, 
          //           rawInfo: client.info, 
          //           timestamp: Date.now()
          //      })
          //      .then(() => logger.info(`[${userId}] backend /wa/profile ok`))
          //      .catch(e => logger.warn(`[${userId}] backend /wa/profile failed`, { error: e && e.message }));
          // });






               // // Список контактов
               // try {
               //      const contacts = await client.getContacts();
               //      const simpleContacts = [];
               //      const seenPhones = new Set();
               //      for (const c of contacts) {
               //           if (!c || !c.id) continue;
                         
               //           // Пропускаем групповые контакты в списке контактов
               //           if (String(c.id._serialized).endsWith('@g.us')) continue;

               //           const phone = c.id.user;
               //           if (!phone) continue;
               //           const normPhone = String(phone).replace(/\D/g, '');

               //           if (seenPhones.has(normPhone)) continue;
               //           seenPhones.add(normPhone);

               //           let avatar = null;
               //           try { avatar = await client.getProfilePicUrl(c.id._serialized).catch(() => null);
               //           } catch(e) { avatar = null; }

               //           simpleContacts.push({
               //                id: c.id._serialized,
               //                phone: normPhone,
               //                raw_phone: phone,
               //                name: c.pushname || c.shortName || null,
               //                isBusiness: !!c.isBusiness,
               //                avatarUrl: avatar,
               //                raw: c
               //           });
               //      }
               //      postToBackend(`/wa/contacts/${userId}`, { contacts: simpleContacts, timestamp: Date.now() })
               //      .then(() => logger.info(`[${userId}] backend /wa/contacts ok`))
               //      .catch(e => logger.warn(`[${userId}] backend /wa/contacts failed`, { error: e && e.message }));
               // } catch (e) { logger.warn('getContacts failed', { error: e.message, stack: e.stack }); }
               
               // // Список диалогов
               // try {
               //      const chats = await client.getChats();
               //      const chatList = [];
               //      const seen = new Set();
               //      for (const ch of chats) {
               //           if (!ch || !ch.id) continue;
               //           const threadId = ch.id._serialized;
               //           const isGroup = !!ch.isGroup;

               //           // ключ дедупа: для групп - threadId, для личных - номер
               //           const phoneKey = isGroup ? threadId : (ch.contact?.id?.user || threadId.split('@')[0]);
               //           if (seen.has(phoneKey)) continue;
               //           seen.add(phoneKey);

               //           // Получим последнее сообщение (если нет - попытаемся загрузить 1)
               //           let lastMsg = ch.lastMessage;
               //           if (!lastMsg) {
               //                try {
               //                     const msgs = await ch.fetchMessages({ limit: 1 });
               //                     if (msgs && msgs.length) lastMsg = msgs[msgs.length - 1];
               //                } catch (e) { /* ignore */ }
               //           }

               //           const last = lastMsg ? {
               //                id: lastMsg.id ? (lastMsg.id._serialized || null) : null,
               //                from: lastMsg.from || null,
               //                author: lastMsg.author || null,
               //                body: lastMsg.body || null,
               //                timestamp: lastMsg.timestamp || null,
               //                isFromMe: !!lastMsg.fromMe,
               //                hasMedia: !!lastMsg.hasMedia
               //           } : null;

               //           chatList.push({
               //                threadId,
               //                isGroup,
               //                name: ch.name || (ch.contact && (ch.contact.pushname || ch.contact.shortName)) || ch.formattedTitle || null,
               //                phone: (!isGroup && ch.contact && ch.contact.id && ch.contact.id.user) ? ch.contact.id.user : null,
               //                lastMessage: last,
               //                unreadCount: ch.unreadCount || 0
               //           });
               //      }
               //      postToBackend(`/wa/chats/${userId}`, { chats: chatList, timestamp: Date.now() })
               //      .then(() => logger.info(`[${userId}] backend /wa/chats ok`))
               //      .catch(e => logger.warn(`[${userId}] backend /wa/chats failed`, { error: e && e.message }));

               //      // История диалога: для активных/последних N чатов собираем историю
               //      const HISTORY_LIMIT_PER_CHAT = 100;
               //      for (const ch of chatList.slice(0, 50)) {
               //           try {
               //                const chatObj = await client.getChatById(ch.threadId);
               //                if (!chatObj) continue;
               //                const msgs = await chatObj.fetchMessages({ limit: HISTORY_LIMIT_PER_CHAT });
               //                const out = [];
               //                const seenMsgIds = new Set();
               //                for (const m of msgs) {
               //                     const mid = m.id ? (m.id._serialized || null) : null;
               //                     if (mid && seenMsgIds.has(mid)) continue;
               //                     if (mid) seenMsgIds.add(mid);
               //                     out.push({
               //                          id: mid,
               //                          from: m.from || null,
               //                          author: m.author || null,
               //                          body: m.body || null,
               //                          timestamp: m.timestamp || null,
               //                          isFromMe: !!m.fromMe,
               //                          hasMedia: !!m.hasMedia,
               //                          // attachments: может быть обработано позже на бекенде
               //                     });
               //                }
               //                if (out.length) {
               //                     postToBackend(`/wa/history/${userId}`, {
               //                          threadId: ch.threadId,
               //                          customer_id: ch.phone || ch.threadId,
               //                          messages: out,
               //                          timestamp: Date.now()
               //                     })
               //                     .then(() => logger.info(`[${userId}] backend /wa/history ok`))
               //                     .catch(e => logger.warn(`[${userId}] backend /wa/history failed`, { error: e && e.message }));
               //                }
               //           } catch (e) { logger.warn(`Failed fetch history for ${ch.threadId}`, e.message || e); }
               //      }
               // } catch (e) { logger.warn('getChats failed', { error: e.message, stack: e.stack }); }