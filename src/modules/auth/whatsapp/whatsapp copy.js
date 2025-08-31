const { backgroundLoad } = require('./backgroundLoad');
const { createWaMessageHandler } = require('./whaMessageHandler');

const express = require('express');
const cors = require('cors');
const fs = require('fs');
const net = require('net');
const path = require('path');
const qrcode = require('qrcode');
const winston = require('winston');
const fetch = require('node-fetch');
const FormData = require('form-data');
const { exec } = require('child_process');
const { Client, LocalAuth, MessageMedia, RemoteAuth  } = require('whatsapp-web.js');
const { MongoStore } = require('wwebjs-mongo');
const mongoose = require('mongoose');

const NODE_UID = (typeof process.getuid === 'function') ? process.getuid() : 1000;
const INTERNAL_WA_SECRET = process.env.INTERNAL_WA_SECRET || "maydan2000223";

const app = express();
app.use(express.json({ limit: '50mb' }));
app.use(express.urlencoded({ limit: '50mb', extended: true }));
app.use(cors({ origin: 'https://mxr.kz', credentials: true}));

const PORT = 8070;
const clients = new Map();
// const DEFAULT_WA_BASE = '/app/wa_session';
const UPLOADS_DIR = process.env.WA_UPLOADS_DIR || '/app/.uploads/business';
if (!fs.existsSync(UPLOADS_DIR)) fs.mkdirSync(UPLOADS_DIR, { recursive: true });
app.use('/wa_uploads', express.static(UPLOADS_DIR));

const BACKEND_BASE = process.env.BACKEND_BASE_URL || 'http://app:8080';

// Безопасный POST на бекенд
async function postToBackend(pathOrUrl, payload) {
     const url = pathOrUrl.startsWith('http') ? pathOrUrl : `${BACKEND_BASE}${pathOrUrl}`;
     const bodyStr = (() => {
          try { 
               return safeStringify(payload); 
          } catch (e) {
               logger.error('[postToBackend] stringify failed', { error: e && e.stack || e.message });
               try { delete payload.raw; return safeStringify(payload); } catch (e2) { throw e2; }
          }
     })();

     try {
          const resp = await fetch(url, {
               method: 'POST',
               headers: { 
                    'Content-Type': 'application/json',
                    'x-internal-token': INTERNAL_WA_SECRET
               },
               body: bodyStr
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

async function uploadMediaToBackend(userId, filename, b64data) {
     const buf = Buffer.from(b64data, 'base64');
     const form = new FormData();
     form.append('file', buf, { filename });

     const url = `${BACKEND_BASE}/api/upload_attachment`;
     const headers = Object.assign({}, form.getHeaders(), { 'x-internal-token': INTERNAL_WA_SECRET });
     const resp = await fetch(url, { 
          method: 'POST', 
          headers, 
          body: form 
     });
     if (!resp.ok) {
          const text = await resp.text().catch(()=>'<no body>');
          throw new Error('upload failed ' + resp.status + ' ' + text);
     }
     return resp.json(); 
}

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

// Настройка логгера
if (!fs.existsSync('logs')) fs.mkdirSync('logs');
const logger = winston.createLogger({
     level: 'debug',
     format: winston.format.combine(
          winston.format.timestamp({ format: 'YYYY-MM-DD HH:mm:ss' }),
          winston.format.errors({ stack: true }),
          winston.format.printf(({ timestamp, level, message, stack, error }) =>
               `${timestamp} [${level.toUpperCase()}] ${stack || (error && error.stack) || message}`
          )
     ),
     transports: [
          new winston.transports.Console(),
          new winston.transports.File({ filename: 'logs/whatsapp.log' })
     ],
});
const attachPageListeners = async (client, userId) => {
     for (let i=0;i<10;i++){
          const page = client.pupPage;
          if (page) {
               page.on('console', msg => logger.warn(`[PAGE CONSOLE] ${msg.type()}: ${msg.text()}`));
               page.on('pageerror', err => logger.error(`[PAGE ERROR] ${err && err.stack || err}`));
               page.on('response', resp => { if (!resp.ok()) logger.warn(`[PAGE RESP] ${resp.status()} ${resp.url()}`); });
               logger.info(`[${userId}] Attached page listeners`);
               return;
          }
          await sleep(1000);
     }
     logger.info(`[${userId}] attach page listeners: page not available after timeout`);
};

mongoose.connect(process.env.MONGODB_URI || 'mongodb://mongo:27017/wa', {
     useNewUrlParser: true,
     useUnifiedTopology: true,
}).then(() => { 
     logger.info('Mongo подключился'); 
     global.sharedStore = new MongoStore({ mongoose });
}).catch(err => {
     logger.error('Mongo connect failed', err);
     process.exit(1);
});
const sharedStore = new MongoStore({ mongoose });

function safeStringify(obj) {
     const seen = new WeakSet();
     return JSON.stringify(obj, function(key, value) {
          if (value && typeof value === 'object') {
               if (seen.has(value)) return '[Circular]';
               seen.add(value);
          }
          if (typeof value === 'function') return value.toString();
          return value;
     });
}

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

     // 2) попробуем pgrep + xargs kill
     try {
          let res = await execAsync(`pgrep -u ${NODE_UID} -f chromium | xargs -r kill -9 || true`);
          if (res && res.stdout) logger && logger.info('pgrep|xargs result: ' + res.stdout.trim());
     } catch (e) {
          logger && logger.warn('pgrep/xargs attempt failed', e && e.message);
     }

     // 3) как fallback: попытка `ps` + awk
     try {
          let res = await execAsync("ps aux | grep -i '[c]hrom' | awk '{print $2}' | xargs -r kill -9 || true");
          if (res && res.stdout) logger && logger.info('ps|awk result: ' + res.stdout.trim());
     } catch (e) {
          logger && logger.warn('ps|awk attempt failed', e && e.message);
     }
     await sleep(250);
}

// function removeLocks(sessionDir) {
//      if (!fs.existsSync(sessionDir)) return;

//      const walk = dir => {
//           let entries;
//           try {
//                entries = fs.readdirSync(dir);
//           } catch (e) {
//                if (e && e.code === 'ENOENT') return;
//                logger.warn(`readdirSync failed for ${dir}`, { error: e && e.message });
//                return;
//           }
//           for (const file of entries) {
//                const full = path.join(dir, file);
//                let stats;
//                try {
//                     stats = fs.statSync(full);
//                } catch (err) {
//                     if (err && err.code === 'ENOENT') continue;
//                     logger.warn(`statSync failed for ${full}`, { error: err && err.message });
//                     continue;
//                }

//                if (stats.isDirectory()) {
//                     walk(full);
//                } else if (/Singleton|LOCK|lock/i.test(file)) {
//                     try {
//                          fs.unlinkSync(full);
//                          logger.info(`Lock file удалён: ${full}`);
//                     } catch (err) {
//                          if (err && err.code !== 'ENOENT') {
//                               logger.warn(`Не смог удалить ${full}: ${err.message}`);
//                          }
//                     }
//                }
//           }
//      };

//      try {
//           walk(sessionDir);
//      } catch (e) {
//           logger.warn(`removeLocks top-level error for ${sessionDir}`, { error: e && e.message });
//      }
// }

const waMessageHandler = createWaMessageHandler({ uploadMediaToBackend, tryPostWithRetry, logger, UPLOAD_THRESHOLD: 2*1024*1024 });

async function getOrCreateClient(userId) {
     let realId = String(userId || '');
     while (realId.startsWith('session-') || realId.startsWith('profile-') || realId.startsWith('puppeteer-profile-')) {
          realId = realId.replace(/^session-/, '').replace(/^profile-/, '').replace(/^puppeteer-profile-/, '');
     }

     userId = realId || String(userId);

     if (!clients.has(userId)) {
          // const sessionDir = path.join(DEFAULT_WA_BASE, `session-${userId}`);
          // const profileDir = path.join(DEFAULT_WA_BASE, `profile-${userId}`);
          // const puppeteerDir = path.join(DEFAULT_WA_BASE, `puppeteer-profile-${userId}`);

          // // Создаём каталоги
          // try { 
          //      fs.mkdirSync(sessionDir, { recursive: true }); 
          // } catch(e) {
          //      logger.warn(`mkdir sessionDir failed: ${e && (e.stack || e.message || String(e))}`); 
          // }
          // try { 
          //      fs.mkdirSync(profileDir, { recursive: true }); 
          // } catch(e) { 
          //      logger.warn(`mkdir profileDir failed: ${e && (e.stack || e.message || String(e))}`); 
          // }
          // try { 
          //      fs.mkdirSync(puppeteerDir, { recursive: true }); 
          // } catch(e) {
          //      logger.warn(`mkdir puppeteerDir failed: ${e && (e.stack || e.message || String(e))}`); 
          // }

          // removeLocks(sessionDir);
          // removeLocks(profileDir);
          // removeLocks(puppeteerDir);

          // const cachePath = path.join(sessionDir, '.wwebjs_cache');
          const client = new Client({
               // authStrategy: new LocalAuth({ clientId: userId, dataPath: DEFAULT_WA_BASE }),
               authStrategy: new RemoteAuth({
                    store: sharedStore,
                    clientId: String(userId),           // делайте уникальный clientId per session
                    backupSyncIntervalMs: 300000,       // каждые 5 минут
               }),
               puppeteer: { 
                    executablePath: process.env.PUPPETEER_EXECUTABLE_PATH || '/usr/bin/chromium-browser',
                    headless: true,
                    dumpio: true,
                    args: [
                         "--no-sandbox",
                         "--disable-setuid-sandbox",
                         "--disable-dev-shm-usage",
                         '--no-first-run',
                         '--no-default-browser-check',
                         "--disable-gpu",
                         "--disable-software-rasterizer",
                         "--no-zygote",
                         "--single-process",
                         "--disable-extensions",
                         '--disable-background-networking',
                         '--disable-sync',
                         "--disable-accelerated-2d-canvas",
                         "--disable-features=TranslateUI",
                         "--disable-features=MediaRouter",
                         "--disable-logging",
                         "--log-level=3",
                         '--mute-audio',
                         '--disable-audio-output',
                         '--disable-features=AudioServiceOutOfProcess'
                    ]
               },
               // webVersionCache: { type: 'local', options: { path: cachePath } },
               // webCache: { type: 'local', options: { path: cachePath } }
          });

          const state = { 
               client, 
               lastQrDataUrl: null, 
               uiReady: false,
               isAuthenticated: false,
               // sessionDir, profileDir, puppeteerDir,
               _backgroundStarted: false,
               _backgroundDone: false,
               _profilePosted: false, 
               destroyed: false
          };
          state._recentMsgs = new Map();

          function makeMsgId(msg) {
               try {
                    if (msg && msg.id && msg.id._serialized) return String(msg.id._serialized);
                    if (msg && msg.id && typeof msg.id === 'string') return msg.id;
                    if (msg && msg.id && msg.id.id) return String(msg.id.id);
                    const from = String(msg.from || msg.to || '');
                    const ts = String(msg.timestamp || Date.now());
                    const txt = String((msg.body || msg.caption || '').slice(0, 120));
                    return `${from}|${ts}|${txt}`;
               } catch (e) { 
                    return `unknown|${Date.now()}`; 
               }
          }

          function seenRecently(msg, ttl = 5000) {
               const id = makeMsgId(msg);
               const now = Date.now();
               const prev = state._recentMsgs.get(id);
               if (prev && (now - prev) < ttl) return true;
               state._recentMsgs.set(id, now);
               if (state._recentMsgs.size > 5000) {
                    for (const [k, v] of state._recentMsgs) {
                         if (now - v > ttl * 2) state._recentMsgs.delete(k);
                         if (state._recentMsgs.size <= 4000) break;
                    }
               }
               return false;
          }

          // временная диагностическая логика
          function logMsgShort(msg, tag = '') {
               try {
                    const id = msg.id?._serialized || msg.id || 'no-id';
                    logger.info(`[${userId}] [${tag}] msg id=${id} from=${msg.from} fromMe=${!!msg.fromMe} ts=${msg.timestamp}`);
               } catch (_) {}
          }
          clients.set(userId, state);
          
          // Когда приходит QR
          client.on('qr', qr => {
               qrcode.toDataURL(qr).then(url => state.lastQrDataUrl = url);
          });

          // После сканирования
          client.on('authenticated', async (session) => {
               state.lastQrDataUrl = null;
               state.uiReady = true;
               state.isAuthenticated = true;
               tryPostWithRetry(userId, `/wa/scan/${userId}`, { session: session ?? null, timestamp: Date.now() })
                    .then(() => logger.info(`[${userId}] /wa/scan posted`))
                    .catch(e => logger.warn(`[${userId}] /wa/scan failed: ${e.message}`));
          });

          client.on('auth_failure', msg => {
               logger.warn(`[${userId}] auth_failure: ${msg}`);
          });

          client.on('disconnected', async reason => {
               logger.warn(`[${userId}] disconnected: ${reason}`);
               state.destroyed = true;
               state.uiReady = false;
               try { await client.destroy(); } catch(e) {_}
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
          
          client.on('error', err => logger.error('client error event', { error: err }));

          client.on('ready', async () => {
               if (state.destroyed || state._backgroundStarted) return;
               state._backgroundStarted = true;
               state.uiReady = true;

               // Попытка отправить профиль
               (async () => {
                    try {
                         const wid = client?.info?.wid?._serialized || null;
                         if (!wid) {
                              logger.warn(`[${userId}] ready: no wid available to post profile`);
                         } else if (!state._profilePosted) {
                              const phone = String(wid).split('@')[0] || null;
                              const name = client?.info?.pushname || null;
                              let isBusiness = false, avatarUrl = null;
                              
                              try {
                                   const me = await client.getContactById(wid).catch(() => null);
                                   isBusiness = !!(me && me.isBusiness);
                                   avatarUrl = await client.getProfilePicUrl(wid).catch(() => null);
                              } catch (e) {
                                   logger.warn(`[${userId}] ready: getContact/getProfilePic failed: ${e && e.message}`);
                              }

                              const payload = { phone, name, isBusiness, avatarUrl, rawInfo: client.info, timestamp: Date.now() };
                              await tryPostWithRetry(userId, `/wa/profile/${userId}`, payload)
                                   .then(() => {
                                        state._profilePosted = true;
                                        logger.info(`[${userId}] ready -> /wa/profile posted`);
                                   })
                                   .catch(e => logger.warn(`[${userId}] ready -> /wa/profile failed: ${e.message}`));
                         } else {
                              logger.info(`[${userId}] ready: profile already posted, skipping`);
                         }
                    } catch (e) {
                         logger.warn(`[${userId}] ready quick profile top-level error: ${e && e.message}`);
                    }
               })();
               backgroundLoad(state, client, userId, { logger, tryPostWithRetry, sleep });
          });

          client.on('message', async msg => {
               try { 
                    if (msg.fromMe) return; 
                    if (seenRecently(msg)) {
                         logger.debug(`[${userId}] dedup skip message (message) ${makeMsgId(msg)}`);
                         return;
                    }
                    logMsgShort(msg, 'message');
                    await waMessageHandler(state, userId, msg, false); 
               } catch (e) { 
                    logger.warn(`[${userId}] waMessageHandler(message) failed`, { error: e && e.message }); 
               }
          });

          client.on('message_create', async msg => {
               try {
                    if (!msg.fromMe) return;
                    if (seenRecently(msg)) {
                         logger.debug(`[${userId}] dedup skip message (message_create) ${makeMsgId(msg)}`);
                         return;
                    }
                    logMsgShort(msg, 'message_create');
                    await waMessageHandler(state, userId, msg, true); 
               } catch (e) { 
                    logger.warn(`[${userId}] waMessageHandler(message_create) failed`, { error: e && e.message }); 
               }
          });

          try {
               await client.initialize();
          } catch (e) {
               logger.error('Ошибка при инициализации клиента', { error: e && (e.stack || e) });
          }
          setTimeout(()=> attachPageListeners(client, userId), 1000);
     }
     return clients.get(userId);
}

// (async function restoreSessions(){
//      try {
//           if (!fs.existsSync(DEFAULT_WA_BASE)) return;

//           const dirs = fs.readdirSync(DEFAULT_WA_BASE, { withFileTypes: true })
//                .filter(d => d.isDirectory())
//                .map(d => d.name)
//                .filter(name => name.startsWith('session-'));
//           const uids = dirs.map(name => name.slice('session-'.length));

//           await Promise.all(
//                uids.map((uid, idx) =>
//                     new Promise(resolve => {
//                          setTimeout(() => {
//                               try {
//                                    const sessionDir = path.join(DEFAULT_WA_BASE, `session-${uid}`);
//                                    const profileDir = path.join(DEFAULT_WA_BASE, `profile-${uid}`);
//                                    removeLocks(sessionDir);
//                                    removeLocks(profileDir);
//                                    getOrCreateClient(uid);
//                                    logger.info(`[startup] reinit wa session: ${uid}`);
//                               } catch (e) {
//                                    logger.warn(`[startup] failed init ${uid}`, { error: e.message, stack: e.stack });
//                               }
//                               resolve();
//                          }, idx * 5000);
//                     })
//                )
//           );
//      } catch (e) {
//           logger.warn('[startup] restoreSessions failed', { error: e.message, stack: e.stack });
//      }
// })();

// Отправка сообщений

app.post('/wa/send', async (req, res) => {
     try {
          logger.info(`[wa/send] payload keys=${JSON.stringify(Object.keys(req.body))}`);

          const { userId, number, message, image_url, media_type, filename } = req.body;
          if (!userId || !number || (!message && !image_url)) {
               return res.status(400).json({ error: 'userId, number и message обязательны' });
          }
          
          const state = await getOrCreateClient(String(userId));
          if (!state || !state.client) return res.status(404).json({ error: 'Клиент не инициализирован' });
     
          // Если клиент аутентифицирован - разрешаем отправлять даже если background ещё работает
          if (!state.isAuthenticated && !state.uiReady) return res.status(409).json({ error: 'WA client not ready' });

          // Нормализуем номер: оставляем только цифры
          const norm = String(number).replace(/\D/g, '');
          if (!norm) return res.status(400).json({ error: 'Неверный номер' });
          const chatId = `${norm}@c.us`;

          if (image_url) {
               try {
                    // ручное скачивание ресурса, чтобы избежать зависимостей от wwebjs fetching
                    const resp = await fetch(image_url);
                    if (!resp.ok) throw new Error(`fetch failed ${resp.status}`);
                    const arrayBuf = await resp.arrayBuffer();
                    const buffer = Buffer.from(arrayBuf);
                    const mimetype = (resp.headers.get('content-type') || '');
                    const b64 = buffer.toString('base64');

                    const media = new MessageMedia(mimetype || 'application/octet-stream', b64, filename);
                    const opts = {};
                    if (media_type === 'document' || (!mimetype.startsWith('image') && !mimetype.startsWith('video'))) {
                         opts.sendMediaAsDocument = true;
                    }

                    await state.client.sendMessage(chatId, media, { caption: message || '', filename, ...opts });
                    return res.json({ status: 'ok', number, message, image_url });
               } catch (err) {
                    logger.warn('send media failed', { error: err.message, stack: err.stack, url: image_url });
                    return res.status(500).json({ error: 'Ошибка при отправке медиа', detail: err.message });
               }
          } else {
               try {
                    await state.client.sendMessage(chatId, message);
                    return res.json({ status: 'ok', number, message });
               } catch (err) {
                    logger.error('[wa/send] send text error', { error: err && err.stack || err.message });
                    return res.status(500).json({ error: 'Ошибка при отправке текста', detail: String(err.message) });
               }
          }
     } catch (err) {
          logger.warn('send failed', { error: err.message, stack: err.stack });
          return res.status(500).json({ error: 'Ошибка при отправке', detail: err.message });
     }
});

// Логаут
app.post('/wa/internal/cleanup', express.json(), async (req, res) => {
     const token = req.header('x-internal-token');
     if (token !== INTERNAL_WA_SECRET) return res.status(401).json({ error: 'unauthorized' });

     const { business_id, service } = req.body || {};
     const userId = String(business_id || '');
     if (!userId) return res.status(400).json({ error: 'business_id required' });

     // const sessionDir = path.join(DEFAULT_WA_BASE, `session-${userId}`);
     // const profileDir = path.join(DEFAULT_WA_BASE, `profile-${userId}`);
     // const puppeteerDir = path.join(DEFAULT_WA_BASE, `puppeteer-profile-${userId}`);
     // const DEFAULT_LOCK = path.join(sessionDir, 'Default', 'SingletonLock');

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
          // try { removeLocks(sessionDir); removeLocks(profileDir); removeLocks(puppeteerDir); } catch(_) {}
          
          // Подождём немного, чтобы процессы успели корректно завершиться
          await sleep(500);

          // // Если остались lock-файлы / файлы в папках - попробуем убить процессы chromium
          // let needExtraKill = false;
          // try {
          //      if (fs.existsSync(sessionDir)) {
          //           const files = fs.readdirSync(sessionDir);
          //           if (files && files.length) needExtraKill = true;
          //      }
          // } catch (e) { 
          //      needExtraKill = true; 
          // }

          // if (needExtraKill) {
          //      logger.info('[cleanup] Attempting to kill leftover Chromium processes for user ' + userId);
          //      try {
          //           await killChromiumProcesses(logger);
          //      } catch (e) { 
          //           logger.warn('[cleanup] killChromiumProcesses failed', e && e.message); 
          //      }
          //      await sleep(400);
          //      // try { removeLocks(sessionDir); removeLocks(profileDir); removeLocks(puppeteerDir); } catch(_) {}
          // }

          // // Безопасно удаляем каталоги
          // for (const dir of [sessionDir, profileDir, puppeteerDir]) {
          //      if (fs.existsSync(dir)) {
          //           try {
          //                fs.rmSync(dir, { recursive: true, force: true });
          //                logger.info(`Removed ${dir}`);
          //           } catch (e) {
          //                logger.warn(`rm failed ${dir}`, e.message);
          //           }
          //      }
          // }
          // if (fs.existsSync(DEFAULT_LOCK)) try { fs.unlinkSync(DEFAULT_LOCK); } catch(e) {}

          return res.json({ status: 'ok' });
     } catch (e) {
          logger.warn('cleanup internal extra failed', { error: e && e.message });
          return res.status(500).json({ error: 'cleanup_failed' });
     }
});

// Отдаём HTML с QR-кодом для конкретного пользователя
app.get('/wa/qr-status/:userId', async (req, res) => {
     const { userId } = req.params;
     try {
          const state = await getOrCreateClient(userId);
          if (!state) return res.status(500).json({ error: 'failed_init' });
          logger.info(`[qr-status] user=${userId} uiReady=${!!state.uiReady} auth=${!!state.isAuthenticated} hasQr=${!!state.lastQrDataUrl}`);

          if (state.uiReady) return res.status(200).json({ uiReady: true, ready: !!state._backgroundDone, authenticated: !!state.isAuthenticated });
          if (state.isAuthenticated) return res.status(200).json({ authenticated: true, ready: !!state._backgroundDone });
          if (state.lastQrDataUrl) return res.status(200).json({ qr: state.lastQrDataUrl, ready: false });

          return res.status(200).json({ ready: false });
     } catch (e) {
          logger.error('qr-status error', { error: e && e.message, stack: e && e.stack });
          return res.status(500).json({ error: 'internal_error' });
     }
});

// Проверка готовности
app.get('/wa/status/:userId', async (req, res) => {
     try {
          const state = await getOrCreateClient(req.params.userId);
          return res.status(200).json({ 
               uiReady: !!state.uiReady, 
               ready: !!state._backgroundDone, 
               authenticated: !!state.isAuthenticated 
          });
     } catch (e) {
          logger.error('/wa/status error', { error: e && e.message, stack: e && e.stack });
          return res.status(500).json({ error: 'internal_error' });
     }
});






// Успех
app.get("/wa/success/:userId", (req, res) => {
     const { userId } = req.params;
     res.redirect(302, `https://mxr.kz/wa/success/${userId}`);
});

app.post('/wa/init/:userId', async (req, res) => {
     const { userId } = req.params;
     try {
          await getOrCreateClient(userId); 
          return res.json({ status: 'ok' });
     } catch (e) {
          logger.warn('init failed', { error: e.message, stack: e.stack });
          return res.status(500).json({ status: 'error' });
     }
});







// Запускаем веб‑сервер
const SHUTDOWN_TIMEOUT = 10_000;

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

     // Закрываем HTTP сервер
     try {
          await new Promise((resolve) => server.close(() => resolve()));
          logger.info('[shutdown] HTTP server closed');
     } catch (e) {
          logger.warn('[shutdown] server.close failed', { error: e && e.message });
     }

     // Уничтожаем клиентов
     await destroyAllClients();

     // Попытка убить оставшиеся chromium
     try { await killChromiumProcesses(logger); } catch (e) {_}

     // Завершаем процесс
     setTimeout(() => {
          logger.info('[shutdown] exiting now');
          process.exit(0);
     }, 100);
     setTimeout(() => process.exit(1), SHUTDOWN_TIMEOUT + 2000);
}
process.on('SIGINT', () => shutdown('SIGINT'));
process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGQUIT', () => shutdown('SIGQUIT'));
process.on('unhandledRejection', (reason) => {
     logger.error('unhandledRejection', { reason });
});
process.on('uncaughtException', (err) => {
     logger.error('uncaughtException', { error: err && err.stack || err });
     shutdown('uncaughtException');
});