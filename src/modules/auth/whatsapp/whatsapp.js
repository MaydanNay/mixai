const { backgroundLoad } = require('./backgroundLoad');
const { createWaMessageHandler } = require('./whaMessageHandler');

const express = require('express');
const cors = require('cors');
const fs = require('fs');
const path = require('path');
const qrcode = require('qrcode');
const winston = require('winston');
const fetch = require('node-fetch');
const FormData = require('form-data');
const { exec } = require('child_process');
const { Client, MessageMedia, RemoteAuth  } = require('whatsapp-web.js');
const { pipeline } = require('stream');
const { promisify } = require('util');
const streamPipeline = promisify(pipeline);

const NODE_UID = (typeof process.getuid === 'function') ? process.getuid() : 1000;
const INTERNAL_WA_SECRET = process.env.INTERNAL_WA_SECRET || "maydan2000223";

const app = express();
app.use(express.json({ limit: '50mb' }));
app.use(express.urlencoded({ limit: '50mb', extended: true }));
app.use(cors({ origin: 'https://mxr.kz', credentials: true}));

const PORT = 8070;
const clients = new Map();
const UPLOADS_DIR = process.env.WA_UPLOADS_DIR || '/app/.uploads/business';
if (!fs.existsSync(UPLOADS_DIR)) fs.mkdirSync(UPLOADS_DIR, { recursive: true });

const recentOutgoing = new Map();
const inflightOutgoing = new Map();
const OUTGOING_TTL = 60000;
app.use('/wa_uploads', express.static(UPLOADS_DIR));

const BACKEND_BASE = process.env.BACKEND_BASE_URL || 'http://app:8080';

// HttpStore — JSON-based (совместим с python, который может сохранять JSON или zip)
function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

// Заменить текущий класс HttpStore этим кодом:
class HttpStore {
     constructor({ baseUrl, timeout = 10000, internalToken = null, maxAttempts = 3, backoffBaseMs = 500, clientId }) {
          if (!clientId) throw new Error("HttpStore requires clientId");

          this.baseUrl = (baseUrl || '').replace(/\/+$/, '');
          this.timeout = timeout;
          this.internalToken = internalToken || process.env.INTERNAL_WA_SECRET || null;
          this.maxAttempts = Number.isFinite(maxAttempts) ? maxAttempts : 3;
          this.backoffBaseMs = Number.isFinite(backoffBaseMs) ? backoffBaseMs : 500;
          this.clientId = clientId || null; 
     }

     _url(pathSuffix) {
          return `${this.baseUrl}${pathSuffix}`;
     }

     // локальный sleep (внутри класса)
     async _sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

     // экспоненциальный бэкофф с джиттером
     _getBackoff(attempt) {
          const base = this.backoffBaseMs * Math.pow(2, Math.max(0, attempt - 1));
          const jitter = Math.floor(Math.random() * Math.min(200, base));
          return base + jitter;
     }

     // fetch с таймаутом через AbortController
     async _fetchWithTimeout(url, opts = {}) {
          const controller = new AbortController();
          const to = setTimeout(() => controller.abort(), this.timeout);
          try {
               const resp = await fetch(url, { ...opts, signal: controller.signal });
               clearTimeout(to);
               return resp;
          } catch (err) {
               clearTimeout(to);
               throw err;
          }
     }

     async sessionExists({ session }) {
          try {
               const url = this._url(`/sessions/${encodeURIComponent(session)}`);
               const resp = await this._fetchWithTimeout(url, { method: 'HEAD' });
               return resp.ok;
          } catch (e) {
               logger && logger.warn(`[HttpStore] sessionExists error for ${session}: ${e && e.message}`);
               return false;
          }
     }

     async save({ session, data }) {
     for (let attempt = 1; attempt <= this.maxAttempts; attempt++) {
          try {
               if (data) {
                    const url = this._url(`/sessions/${encodeURIComponent(session)}`);
                    const headers = { 'Content-Type': 'application/json' };
                    if (this.internalToken) headers['x-internal-token'] = this.internalToken;
                    if (this.clientId) headers['x-business-id'] = this.clientId;
                    const body = JSON.stringify({ session: data });
                    
                    const resp = await this._fetchWithTimeout(url, { 
                         method: 'POST', 
                         headers, 
                         body 
                    });
                    if (!resp.ok) {
                         const text = await resp.text().catch(() => '<no body>');
                         throw new Error(`save(json) failed ${resp.status} ${text}`);
                    }
                    try { return await resp.json(); } catch (_) { return null; }
               }

               const zipPath = `${session}.zip`;
               if (!fs.existsSync(zipPath)) {
                    throw new Error(`local zip not found: ${zipPath}`);
               }

               const url = this._url(`/sessions/${encodeURIComponent(session)}`);
               const form = new FormData();
               form.append('file', fs.createReadStream(zipPath), { filename: path.basename(zipPath) });
               const headers = Object.assign({}, form.getHeaders());
               if (this.internalToken) headers['x-internal-token'] = this.internalToken;
               if (this.clientId) headers['x-business-id'] = this.clientId;

               const resp = await this._fetchWithTimeout(url, { 
                    method: 'POST', 
                    headers, 
                    body: form 
               });
               if (!resp.ok) {
                    const text = await resp.text().catch(() => '<no body>');
                    throw new Error(`save(upload) failed ${resp.status} ${text}`);
               }
               try { return await resp.json(); } catch (_) { return null; }
          } catch (err) {
               logger && logger.warn(`[HttpStore] save attempt ${attempt} for ${session} failed: ${err && err.message}`);
               if (attempt === this.maxAttempts) {
                    logger && logger.error(`[HttpStore] save final failure for ${session}`, { error: err && (err.stack || err) });
                    throw err;
               }
               const backoff = this._getBackoff(attempt);
               await this._sleep(backoff);
          }
     }
     }

     async extract({ session, path: outPath }) {
          const downloadPath = outPath || `${session}.zip`;
          const tmpPath = `${downloadPath}.tmp`;

          for (let attempt = 1; attempt <= this.maxAttempts; attempt++) {
               try {
                    const url = this._url(`/sessions/${encodeURIComponent(session)}?download=1`);
                    const headers = {};
                    if (this.internalToken) headers['x-internal-token'] = this.internalToken;

                    const resp = await this._fetchWithTimeout(url, { 
                         method: 'GET', 
                         headers 
                    });
                    if (!resp.ok) {
                         const text = await resp.text().catch(() => '<no body>');
                         throw new Error(`extract failed ${resp.status} ${text}`);
                    }

                    await streamPipeline(resp.body, fs.createWriteStream(tmpPath));
                    const stat = await fs.promises.stat(tmpPath);
                    if (!stat || stat.size === 0) {
                         await fs.promises.unlink(tmpPath).catch(()=>{});
                         throw new Error('extract downloaded empty file');
                    }

                    await fs.promises.rename(tmpPath, downloadPath);
                    logger && logger.info(`[HttpStore] extract succeeded for ${session} -> ${downloadPath}`);
                    return true;
               } catch (err) {
                    logger && logger.warn(`[HttpStore] extract attempt ${attempt} for ${session} failed: ${err && err.message}`);
                    try { await fs.promises.unlink(tmpPath).catch(()=>{}); } catch(_) {}
                    if (attempt === this.maxAttempts) {
                         logger && logger.error(`[HttpStore] extract final failure for ${session}`, { error: err && (err.stack || err) });
                         throw err;
                    }
                    const backoff = this._getBackoff(attempt);
                    await this._sleep(backoff);
               }
          }
     }

     async delete({ session }) {
          for (let attempt = 1; attempt <= this.maxAttempts; attempt++) {
               try {
                    const url = this._url(`/sessions/${encodeURIComponent(session)}`);
                    const headers = {};
                    if (this.internalToken) headers['x-internal-token'] = this.internalToken;
                    
                    const resp = await this._fetchWithTimeout(url, { 
                         method: 'DELETE', 
                         headers 
                    });
                    if (!resp.ok) {
                         const text = await resp.text().catch(() => '<no body>');
                         throw new Error(`delete failed ${resp.status} ${text}`);
                    }
                    try { return await resp.json(); } catch (_) { return null; }
               } catch (err) {
                    logger && logger.warn(`[HttpStore] delete attempt ${attempt} for ${session} failed: ${err && err.message}`);
                    if (attempt === this.maxAttempts) {
                         logger && logger.error(`[HttpStore] delete final failure for ${session}`, { error: err && (err.stack || err) });
                         throw err;
                    }
                    const backoff = this._getBackoff(attempt);
                    await this._sleep(backoff);
               }
          }
     }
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
const attachPageListeners = async (client, userId, state) => {
     for (let i=0; i<10; i++){
          const page = client.pupPage;
          if (page) {
               page.on('console', msg => logger.warn(`[PAGE CONSOLE] ${msg.type()}: ${msg.text()}`));
               page.on('pageerror', err => logger.error(`[PAGE ERROR] ${err && err.stack || err}`));
               page.on('response', async resp => {
                    try {
                         if (!resp.ok()) logger.warn(`[PAGE RESP] ${resp.status()} ${resp.url()}`);
                         const url = resp.url();
                         if (url.includes('web.whatsapp.com') && resp.status() >= 400) {
                              logger.warn(`[${userId}] whatsapp page response ${resp.status()} for ${url}`);
                         }
                    } catch(e){}
               });
               page.on('framenavigated', frame => {
                    logger.info(`[${userId}] frame navigated: ${frame.url()}`);
                    if (state) state._pageErrorCount = 0;
                    if (state) state._pageErrorFirstAt = 0;
               });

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
          if (!res.err) {
               if (res.stdout && res.stdout.trim().length > 0) {
                    logger && logger.info(`pkill -u ${NODE_UID} -f chromium executed, pids: ${res.stdout.trim()}`);
               } else {
                    logger && logger.info(`pkill executed but no chromium processes found for uid=${NODE_UID}`);
               }
          } else {
               logger && logger.warn('pkill returned error', { err: res.err });
          }
     } catch (e) {
          logger && logger.warn('pkill attempt failed', e && e.message);
     }
     await sleep(250);

     try {
          let res = await execAsync(`pgrep -u ${NODE_UID} -f chromium | xargs -r kill -9 || true`);
          if (res && res.stdout && res.stdout.trim()) {
               logger && logger.info('pgrep|xargs result: ' + res.stdout.trim());
          } else {
               logger && logger.info('pgrep|xargs: no chromium processes found');
          }
     } catch (e) {
          logger && logger.warn('pgrep/xargs attempt failed', e && e.message);
     }

     try {
          let res = await execAsync("ps aux | grep -i '[c]hrom' | awk '{print $2}' | xargs -r kill -9 || true");
          if (res && res.stdout && res.stdout.trim()) {
               logger && logger.info('ps|awk result: ' + res.stdout.trim());
          } else {
               logger && logger.info('ps|awk: no chromium processes found');
          }
     } catch (e) {
          logger && logger.warn('ps|awk attempt failed', e && e.message);
     }
     await sleep(250);
}


const waMessageHandler = createWaMessageHandler({ uploadMediaToBackend, tryPostWithRetry, logger, UPLOAD_THRESHOLD: 2*1024*1024 });

async function getOrCreateClient(userId) {
     let realId = String(userId || '');
     while (realId.startsWith('session-') || realId.startsWith('profile-') || realId.startsWith('puppeteer-profile-')) {
          realId = realId.replace(/^session-/, '').replace(/^profile-/, '').replace(/^puppeteer-profile-/, '');
     }

     userId = realId || String(userId);
     if (!clients.has(userId)) {
          const sharedStore = new HttpStore({
               baseUrl: process.env.WA_SESSION_API || 'http://app:8080/wa_sessions',
               timeout: 15000,
               internalToken: process.env.INTERNAL_WA_SECRET || INTERNAL_WA_SECRET,
               maxAttempts: 3,
               backoffBaseMs: 800,
               clientId: String(userId)
          });

          // КЭШ
          const CACHE_BASE = process.env.WEB_CACHE_DIR || '/data/wweb_cache';
          const cachePath = path.join(CACHE_BASE, `cache-${userId}`);
          fs.mkdirSync(cachePath, { recursive: true });

          const client = new Client({
               authStrategy: new RemoteAuth({
                    store: sharedStore,
                    clientId: String(userId),
                    backupSyncIntervalMs: 300000,
               }),
               puppeteer: { 
                    executablePath: process.env.PUPPETEER_EXECUTABLE_PATH || '/usr/bin/chromium-browser',
                    headless: true,
                    dumpio: false,
                    args: [
                         '--no-sandbox',
                         '--disable-setuid-sandbox',
                         '--disable-dev-shm-usage',
                         '--no-first-run',
                         '--no-default-browser-check',
                         '--disable-gpu',
                         '--disable-extensions',
                         '--mute-audio',
                         '--disable-audio',
                         '--disable-background-networking',
                         '--disable-sync',
                         '--disable-accelerated-2d-canvas',
                         '--disable-features=TranslateUI,MediaRouter,AudioServiceOutOfProcess',
                         '--disable-software-rasterizer',
                         '--log-level=3',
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
               destroyed: false,
               _backgroundStarted: false,
               _backgroundDone: false,
               _profilePosted: false, 
               _pageErrorCount: 0,
               _pageErrorFirstAt: 0,
               _restarting: false,
               _recentMsgs: new Map()
          };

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
          
          state.sharedStore = sharedStore;

          client.on('pageerror', async (err) => {
               try {
               const msg = String(err && (err.message || err));
               logger.error(`[${userId}] PAGE ERROR: ${msg}`, { stack: err && err.stack });

               // попробуем получить контекст страницы — url и короткий фрагмент содержимого
               try {
                    const page = client.pupPage;
                    if (page) {
                    const url = await page.url().catch(()=>'<no-url>');
                    logger.warn(`[${userId}] page url at error: ${url}`);
                    // осторожно: не логируем полностью большой HTML — берём первые 10k символов
                    const content = await page.content().catch(()=>'<no-content>');
                    if (content && content.length > 0) {
                         logger.warn(`[${userId}] page content head: ${content.slice(0, 10000).replace(/\s+/g, ' ')}`);
                    }
                    }
               } catch(e){ /* best-effort */ }

               // специфичная логика для "window is not defined"
               if (msg.includes('window is not defined')) {
                    if (!state._pageErrorFirstAt) state._pageErrorFirstAt = Date.now();
                    state._pageErrorCount = (state._pageErrorCount || 0) + 1;
                    logger.warn(`[${userId}] pageErrorCount=${state._pageErrorCount}, firstAt=${state._pageErrorFirstAt}`);

                    // 3 errors inside 2 minutes -> restart sequence (guarded by _restarting)
                    const withinWindow = (Date.now() - state._pageErrorFirstAt) < (2 * 60 * 1000);
                    if (state._pageErrorCount >= 3 && withinWindow && !state._restarting) {
                    logger.warn(`[${userId}] Too many 'window is not defined' errors — restarting client`);
                    state._restarting = true;

                    // try remove remote session (best-effort)
                    try {
                         if (state.sharedStore && typeof state.sharedStore.delete === 'function') {
                         await state.sharedStore.delete({ session: `RemoteAuth-${userId}` }).catch(()=>{});
                         logger.warn(`[${userId}] remote session deletion attempted`);
                         }
                    } catch(e){ logger.warn(`[${userId}] remote delete failed: ${e && e.message}`); }

                    // destroy client
                    try {
                         state.destroyed = true;
                         if (state.client && typeof state.client.logout === 'function') await state.client.logout().catch(()=>{});
                         if (state.client && typeof state.client.destroy === 'function') await state.client.destroy().catch(()=>{});
                    } catch(e){ logger.warn(`[${userId}] error during destroy: ${e && e.message}`); }

                    // remove local cache dir (best-effort)
                    try {
                         const CACHE_BASE = process.env.WEB_CACHE_DIR || '/data/wweb_cache';
                         const cachePath = path.join(CACHE_BASE, `cache-${userId}`);
                         await fs.promises.rm(cachePath, { recursive: true, force: true }).catch(()=>{});
                         logger.info(`[${userId}] removed cachePath ${cachePath}`);
                    } catch(e){ logger.warn(`[${userId}] rm cache failed: ${e && e.message}`); }

                    // remove client and schedule reinit
                    clients.delete(userId);
                    // reset counters to avoid immediate rerun
                    state._pageErrorCount = 0;
                    state._pageErrorFirstAt = 0;

                    setTimeout(() => {
                         getOrCreateClient(userId).catch(e => logger.warn(`[${userId}] reinit failed: ${e && e.message}`));
                    }, 2000);

                    // allow new restart attempts after 30s
                    setTimeout(() => { state._restarting = false; }, 30_000);
                    } else {
                    // Если серия уже старая -> начинаем новую серию
                    if (state._pageErrorFirstAt && (Date.now() - state._pageErrorFirstAt) >= 2*60*1000) {
                         state._pageErrorCount = 1;
                         state._pageErrorFirstAt = Date.now();
                    }
                    }
               }
               } catch(e) {
                    logger.warn(`[${userId}] pageerror handler failed: ${e && e.message}`);
               }
          });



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
          
          client.on('error', err => {
               logger.error('client error event', { error: err });
          });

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
          // Дополнительно отслеживаем события навигации (помогает понять reloads)
          setTimeout(() => { 
               try { 
                    attachPageListeners(client, userId, state); 
               } catch(e){} 
          }, 1000);
     }
     return clients.get(userId);
}

// Отправка сообщений
app.post('/wa/send', async (req, res) => {
     const started = Date.now();
     try {
          logger.info(`[wa/send] payload keys=${JSON.stringify(Object.keys(req.body))}`);

          const { userId, number, message, image_url, media_type, filename, idempotencyKey } = req.body;
          if (!userId || !number || (!message && !image_url)) {
               return res.status(400).json({ error: 'userId, number и message обязательны' });
          }
          
          // Нормализуем number и chatId
          const norm = String(number).replace(/\D/g, '');
          if (!norm) return res.status(400).json({ error: 'Неверный номер' });
          const chatId = `${norm}@c.us`;

          // Ключ дедупликации
          const key = idempotencyKey 
               ? `idemp:${String(userId)}:${String(idempotencyKey)}` 
               : `auto:${String(userId)}:${chatId}:${String(message || image_url).slice(0,200)}`;
          
          // 1) если недавно успешно отправляли — пропускаем
          const now = Date.now();
          const prev = recentOutgoing.get(key);
          if (prev && (now - prev) < OUTGOING_TTL) {
               logger && logger.warn(`[wa/send] duplicate suppressed for key=${key} idempotency=${idempotencyKey || '<none>'}`);
               return res.json({ status: 'ok', duplicate: true }); 
          }

          // 2) если уже идёт отправка — подавляем параллельно
          if (inflightOutgoing.has(key)) {
               logger && logger.warn(`[wa/send] inflight suppressed for key=${key}`);
               return res.json({ status: 'ok', duplicate: true, reason: 'inflight' });
          }

          // резервируем inflight (чтобы параллельные запросы не прошли)
          inflightOutgoing.set(key, Date.now());

          // recentOutgoing.set(key, now);
          // setTimeout(() => recentOutgoing.delete(key), OUTGOING_TTL);
             
          // Клиент
          let state;
          try {
               state = await getOrCreateClient(String(userId));
          } catch (e) {
               inflightOutgoing.delete(key);
               logger.warn('[wa/send] getOrCreateClient failed', { error: e && e.message });
               return res.status(500).json({ error: 'Клиент инициализироваться не смог' });
          }
          if (!state || !state.client) {
               inflightOutgoing.delete(key);
               return res.status(404).json({ error: 'Клиент не инициализирован' });
          }
          if (!state.isAuthenticated && !state.uiReady) {
               inflightOutgoing.delete(key);
               return res.status(409).json({ error: 'WA client not ready' });
          }

          logger.info(`[wa/send] performing send user=${userId} chat=${chatId} key=${key} idempotency=${idempotencyKey || '<none>'}`);
          
          // === ОТПРАВКА ===
          let sent = false;
          try {
               if (image_url) {
                    const downloadWithRetry = async (url, retries = 3, timeoutMs = 15_000) => {
                         for (let attempt = 1; attempt <= retries; attempt++) {
                              try {
                                   const ctrl = new AbortController();
                                   const to = setTimeout(() => ctrl.abort(), timeoutMs);
                                   const resp = await fetch(url, { signal: ctrl.signal });
                                   clearTimeout(to);

                                   if (!resp.ok) throw new Error(`fetch failed ${resp.status}`);
                                   const buf = Buffer.from(await resp.arrayBuffer());
                                   return {
                                        buffer: buf,
                                        mimetype: resp.headers.get('content-type') || 'application/octet-stream'
                                   };
                              } catch (e) {
                                   if (attempt === retries) throw e;
                                   logger.warn(`[wa/send] retry download ${attempt}/${retries} failed: ${e.message}`);
                                   await new Promise(r => setTimeout(r, attempt * 1000));
                              }
                         }
                    };

                    const { buffer, mimetype } = await downloadWithRetry(image_url);
                    const b64 = buffer.toString('base64');
                    const media = new MessageMedia(mimetype || 'application/octet-stream', b64, filename);
                    
                    const opts = {};
                    if (media_type === 'document' || (!mimetype.startsWith('image') && !mimetype.startsWith('video'))) {
                         opts.sendMediaAsDocument = true;
                    }

                    await state.client.sendMessage(chatId, media, { caption: message || '', filename, ...opts });

                    logger.info(`[wa/send] sent media to=${chatId} size=${buffer.length}B mime=${mimetype} elapsed=${Date.now()-started}ms`);
                    sent = true;
                    return res.json({ status: 'ok', number, message, image_url });
               } else {
                    await state.client.sendMessage(chatId, message);
                    logger.info(`[wa/send] sent text to=${chatId} len=${message.length} elapsed=${Date.now()-started}ms`);
                    sent = true;
                    return res.json({ status: 'ok', number, message });
               }
          } catch (err) {
               logger.error('[wa/send] send error', { error: err && (err.stack || err.message) });
               return res.status(500).json({ error: 'Ошибка при отправке', detail: String(err && err.message) });
          } finally {
               inflightOutgoing.delete(key);
               if (sent) {
                    const sentAt = Date.now();
                    recentOutgoing.set(key, sentAt);
                    setTimeout(() => recentOutgoing.delete(key), OUTGOING_TTL);
               }
          }
     } catch (err) {
          logger.warn('[wa/send] send failed', { error: err.stack || err.message });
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
          await sleep(500);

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