// import { backgroundLoad } from 'src/modules/auth/whatsapp/backgroundLoad.js';

const express = require('express');
const cors = require('cors');
const fs = require('fs');
const net = require('net');
const path = require('path');
const qrcode = require('qrcode');
const winston = require('winston');
const fetch = require('node-fetch');
const FormData = require('form-data');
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

const BACKEND_BASE = process.env.BACKEND_BASE_URL || 'http://app:8080';

// Ждём пока backend (app) станет доступен
async function waitForBackend(timeoutMs = 30000, interval = 1000) {
     const start = Date.now();
     const url = new URL(BACKEND_BASE);

     while (Date.now() - start < timeoutMs) {
          // 1) HTTP check
          try {
               // попробуй явный health path, если есть — лучше использовать его
               const resp = await fetch(`${BACKEND_BASE}/health`);
               if (resp && resp.ok) {
                    logger.info(`[waitForBackend] HTTP health ok for ${BACKEND_BASE}`);
                    return true;
               }
          } catch (e) {_}

          // 2) TCP fallback — быстрее и надёжнее для раннего старта
          try {
               const ok = await new Promise(resolve => {
                    const s = new net.Socket();
                    let finished = false;

                    s.setTimeout(1000);
                    s.once('error', () => { if (!finished) { finished = true; s.destroy(); resolve(false); } });
                    s.once('timeout', () => { if (!finished) { finished = true; s.destroy(); resolve(false); } });

                    s.connect(url.port || 80, url.hostname, () => {
                         if (!finished) { finished = true; s.end(); resolve(true); }
                    });
               });

               if (ok) {
                    logger.info(`[waitForBackend] TCP connect ok ${url.hostname}:${url.port || 80}`);
                    return true;
               }
          } catch (e) {_}

          await sleep(interval);
     }
     logger.warn(`[waitForBackend] timed out after ${timeoutMs}ms waiting for ${BACKEND_BASE}`);
     return false;
}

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

// Фоновая задача: сохраняем сессию и загружаем профиль/контакты/чаты/историю
async function backgroundLoad(state, client, userId) {
     if (state.destroyed || state._backgroundDone) return;

     try {
          // ПРОФИЛЬ
          if (!state._profilePosted) {
               const wid = client?.info?.wid?._serialized;
               if (!wid) {
                    logger.warn(`[${userId}] backgroundLoad: no wid (skipping profile step, continuing with contacts/chats)`);
               } else {
                    // существующий код по извлечению phone/name и посту профиля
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
                         }).then(() => { state._profilePosted = true;
                         }).catch(e => logger.warn(`[${userId}] /wa/profile failed: ${e.message}`));
                    } else {
                         logger.warn(`[${userId}] backgroundLoad: skip /wa/profile: phone is null`);
                    }
               }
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

          // const cachePath = `${DEFAULT_WA_BASE}/.wwebjs_cache`;
          const cachePath = path.join(sessionDir, '.wwebjs_cache');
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
                         "--disable-accelerated-2d-canvas",
                         '--disable-gpu',
                         // "--disable-features=site-per-process",
                         // "--disable-features=IsolateOrigins",
                         '--disable-software-rasterizer',
                         // '--remote-debugging-port=9222',
                    ]
               },
               webVersionCache: { type: 'local', options: { path: cachePath } },
               webCache: { type: 'local', options: { path: cachePath } }
          });

          const state = { 
               client, 
               lastQrDataUrl: null, 
               uiReady: false,
               isAuthenticated: false,
               sessionDir, profileDir, puppeteerDir,
               _backgroundStarted: false,
               _backgroundDone: false,
               _profilePosted: false, 
               destroyed: false
          };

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

               // Подождать backend до 30s
               try {
                    const ok = await waitForBackend(30000, 1000);
                    if (!ok) logger.warn(`[${userId}] backend not reachable within 30s — tryPostWithRetry will handle eventual retries`);
               } catch(_) {}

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

          client.on('ready', async () => {
               if (state.destroyed || state._backgroundStarted) return;
               state._backgroundStarted = true;
               state.uiReady = true;

               logger.info(`[${userId}] ready -> start background load`);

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
                              logger.info(`[${userId}] ready quick profile preview`, { phone, name, hasAvatar: !!avatarUrl });

                              // подождать backend до 30s
                              try {
                                   const ok = await waitForBackend(30000, 1000);
                                   if (!ok) logger.warn(`[${userId}] backend not reachable within 30s — tryPostWithRetry will handle eventual retries`);
                              } catch(_) {}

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
                              if (media && media.data) {
                                   // Определяем расширение / оригинальное имя аккуратно
                                   let ext = null;
                                   let originalFilename = null;

                                   // prefer media.filename (если puppeteer/whatsapp вернуло)
                                   if (media && media.filename) {
                                   originalFilename = media.filename;
                                   ext = path.extname(media.filename).replace(/^\./, '');
                                   }

                                   // fallback — если пользователь прислал имя в body ("file.docx")
                                   if (!ext && msg.body && typeof msg.body === 'string') {
                                   const b = msg.body.trim();
                                   if (/\.[a-zA-Z0-9]{1,6}$/.test(b) && b.length < 200) {
                                        originalFilename = b.replace(/^["']|["']$/g, '');
                                        ext = (path.extname(originalFilename) || '').replace(/^\./, '') || null;
                                   }
                                   }

                                   // final fallback — из mimetype
                                   if (!ext && media && media.mimetype) {
                                   ext = (media.mimetype.split('/')[1] || '').split('+')[0] || 'bin';
                                   }
                                   const idPart = (msg.id && (msg.id._serialized || msg.id.id)) ? (msg.id._serialized || msg.id.id) : Date.now();
                                   const generatedFilename = `${Date.now()}-${idPart}${ext ? '.'+ext : '.bin'}`;

                                   // const ext = (media.mimetype && media.mimetype.split('/')[1]) ? media.mimetype.split('/')[1].split('+')[0] : 'bin';
                                   // const idPart = (msg.id && (msg.id._serialized || msg.id.id)) ? (msg.id._serialized || msg.id.id) : Date.now();
                                   // const generatedFilename = `${Date.now()}-${idPart}.${ext}`;

                                   // Оригинальное название файла
                                   // let originalFilename = null;
                                   // if (msg.body && typeof msg.body === 'string') {
                                   //      const b = msg.body.trim();
                                   //      if (/\.[a-zA-Z0-9]{1,6}$/.test(b) && b.length < 200) {
                                   //           originalFilename = b.replace(/^["']|["']$/g, '');
                                   //      }
                                   // }
                                   
                                   // Размер файла
                                   const bytes = Buffer.byteLength(media.data, 'base64');
                                   const UPLOAD_THRESHOLD = 2 * 1024 * 1024;
                                   if (bytes > UPLOAD_THRESHOLD) {
                                        try {
                                             const uploaded = await uploadMediaToBackend(userId, generatedFilename, media.data);
                                             mediaPayload = {
                                                  mimetype: media.mimetype,
                                                  filename: generatedFilename,
                                                  url: uploaded.url,
                                                  original_filename: uploaded.name || originalFilename || media.filename || generatedFilename
                                             };
                                        } catch (err) {
                                             logger.warn(`[${userId}] uploadMediaToBackend failed`, { error: err.message, mimetype: media.mimetype, bytes });
                                             mediaPayload = {
                                                  mimetype: media.mimetype,
                                                  filename: generatedFilename,
                                                  data: media.data,
                                                  original_filename: originalFilename || media.filename || generatedFilename
                                             };
                                        }
                                   } else {
                                        mediaPayload = {
                                             mimetype: media.mimetype,
                                             filename: generatedFilename,
                                             data: media.data,
                                             original_filename: originalFilename || media.filename || generatedFilename
                                        };
                                   }
                              }
                         } catch (e) {
                              logger.warn('media download failed', { error: e.message });
                         }
                    }

                    // компактный безопасный preview raw
                    let raw_preview = {};
                    try {
                         raw_preview = {
                              id: msg.id ? (msg.id._serialized || null) : null,
                              from: msg.from || null,
                              author: msg.author || null,
                              type: msg.type || null,
                              hasMedia: !!msg.hasMedia,
                              fromMe: !!msg.fromMe
                         };
                    } catch (e) {
                         raw_preview = { note: 'raw preview failed' };
                    }

                    // Исключаем отправку название файла как сообщение
                    let payloadBody = msg.body || null;
                    if (msg.hasMedia && payloadBody && typeof payloadBody === 'string') {
                         const b = payloadBody.trim();
                         const looksLikeFilename = /\.[a-zA-Z0-9]{1,6}$/.test(b) && b.length < 200;
                         if (looksLikeFilename) {
                              if (originalFilename && (b === originalFilename || b === `"${originalFilename}"` || b === `'${originalFilename}'`)) {
                                   payloadBody = null;
                              }
                         }
                    }

                    // Формируем payload
                    const payload = {
                         id: msg.id ? (msg.id._serialized || null) : null,
                         from: msg.from,
                         phone: contact ? contact.id.user : null,
                         name: contact ? (contact.pushname || contact.shortName) : null,
                         type: msg.type || null,
                         body: payloadBody,
                         hasMedia: !!msg.hasMedia,
                         media: mediaPayload,
                         timestamp: msg.timestamp,
                         isGroup: msg.from && String(msg.from).endsWith('@g.us'),
                         isFromMe: !!msg.fromMe,
                         raw: raw_preview
                    };
                    await tryPostWithRetry(userId, `/wa/message/${userId}`, payload)
                         .then(() => {
                              state._profilePosted = true;
                              logger.info(`[${userId}] message -> /wa/message posted`);
                         })
                         .catch(e => logger.warn(`[${userId}] message -> /wa/message failed: ${e.message}`));
               } catch (e) { 
                    const msgPreview = {
                         id: msg?.id?._serialized || null,
                         from: msg?.from || null,
                         type: msg?.type || null,
                         hasMedia: !!msg?.hasMedia,
                         bodySnippet: typeof msg?.body === 'string' ? (msg.body.length > 200 ? msg.body.slice(0,200) + '…' : msg.body) : null
                    };
                    logger.error('message handler failed', { error: e && e.message, stack: e && e.stack, msgPreview });
               }
          });
          client.initialize();
          setTimeout(()=> attachPageListeners(client, userId), 1000);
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
                         }, idx * 5000);
                    })
               )
          );
     } catch (e) {
          logger.warn('[startup] restoreSessions failed', { error: e.message, stack: e.stack });
     }
})();

// Отправка сообщений
app.post('/wa/send', async (req, res) => {
     try {
          logger.info('[wa/send] payload keys=%j', Object.keys(req.body));

          const { userId, number, message, image_url, media_type, filename } = req.body;
          if (!userId || !number || (!message && !image_url)) {
               return res.status(400).json({ error: 'userId, number и message обязательны' });
          }
          
          const state = getOrCreateClient(String(userId));
          if (!state || !state.client) return res.status(404).json({ error: 'Клиент не инициализирован' });
     
          // Если клиент аутентифицирован - разрешаем отправлять даже если background ещё работает
          if (!state.isAuthenticated && !state.uiReady) return res.status(409).json({ error: 'WA client not ready' });

          // Нормализуем номер: оставляем только цифры
          const norm = String(number).replace(/\D/g, '');
          if (!norm) return res.status(400).json({ error: 'Неверный номер' });
          const chatId = `${norm}@c.us`;

          // if (image_url) {
          //      try {
          //           const media = await MessageMedia.fromUrl(image_url, { filename })
          //                .catch(e => { throw e; });
          //           const mimetype = media && media.mimetype ? media.mimetype : '';
          //           const opts = {};

          //           if (media_type === 'document' || (!mimetype.startsWith('image') && !mimetype.startsWith('video'))) {
          //                opts.sendMediaAsDocument = true;
          //           }

          //           // Отправляем сообщение
          //           await state.client.sendMessage(chatId, media, { caption: message || '', filename, ...opts });

          //           return res.json({ status: 'ok', number, message, image_url });
          //      } catch (err) {
          //           logger.warn('send media failed', { error: err.message, stack: err.stack });
          //           return res.status(500).json({ error: 'Ошибка при отправке медиа', detail: err.message });
          //      }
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
                    if (files && files.length) needExtraKill = true;
               }
          } catch (e) { 
               needExtraKill = true; 
          }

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

          // Щадящая зачистка: удаляем только lock-файлы и оставляем LocalAuth/профиль.
          // Это сохраняет сессию для автоматического восстановления при рестарте.
          try {
               removeLocks(sessionDir);
               removeLocks(profileDir);
               removeLocks(puppeteerDir);
               logger.info(`[cleanup] removed lock files for ${userId} (preserved session data)`);
          } catch (e) {
               logger.warn(`[cleanup] removeLocks failed`, { error: e && e.message });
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
     shutdown('uncaughtException');
});