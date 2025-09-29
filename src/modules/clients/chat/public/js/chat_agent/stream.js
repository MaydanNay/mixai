// src/modules/clients/chat/public/js/chat_agent/stream.js

import { replaceLocalMessageInCache } from '/project/js/projectManager.js'
import { appendMessage, renderToolBlockUnderMessage, isEmptyAssistantMessage } from '/chat/js/messageRenderer.js';

// Буферы и лимиты
const MAX_PENDING = 500;              // максимум сообщений в очереди отправки
const MAX_INCOMING_PER_KEY = 500;     // максимум сообщений в буфере одного thread/project
const MAX_INCOMING_KEYS = 500;        // сколько разных ключей (thread:*, project:*) держим
const MAX_ACKS = 1000

const incomingBuffer = new Map();
const incomingIndex = new Map();
const RECENT_MSG_TTL = 60 * 1000;
const recentMessageIds = new Map();
const RECENT_MSG_MAX = 2000;

const MAX_MISSED_PONGS = 5;
const PING_INTERVAL_MS = 25000;
const PONG_WAIT_MS = 25000;

export let socket;
let _connectLock = false;
let uiBatch = [];
let uiFlushPending = false;
let pendingQueue = [];
let openPromise = null;
let openResolve = null;
let openReject = null;
let _manualClose = false;
let reconnectAttempts = 0;
let _lastAgentId = '';
let _lastProjectId = null;
let _lastThreadId = null;
let _connectedAgentId = null;
let _connectedProjectId = null;
let _connectedThreadId = null;
let ackCallbacks = new Map();
let queuedAckPlaceholders = new Map();
let _lastConnectRequestTs = 0;
let _requestedAgent = null;
let _requestedProject = null;
let _requestedThread = null;
let _closingWaitPromise = null;
let _closingWaitResolve = null;
let _currentOpeningId = null;
let _connectDebounceMs = 2000;

window.__wsOpenCount = window.__wsOpenCount || 0;

const streamingBuffers = new Map();
const STREAM_INACTIVITY_TIMEOUT = 30 * 1000;

// add near other maps
const pendingSubscribes = new Map();
const SUBSCRIBE_TIMEOUT_MS = 9000;

function _sendSubscribeAndWait(sock, project_id, thread_id, timeoutMs = SUBSCRIBE_TIMEOUT_MS) {
    let reqId = null;
    let timeoutId = null;
    return new Promise((resolve, reject) => {
        try {
            if (!sock || sock.readyState !== WebSocket.OPEN) return reject(new Error('socket_not_open'));
            do { reqId = makeIdempotencyKey(); } while (pendingSubscribes.has(reqId));
            const payload = { type: 'subscribe', req_id: reqId, project_id: project_id || null, thread_id: thread_id || null };
            const connId = sock.__connectId || null;

            // Регистрируем ожидание
            const timeoutId = setTimeout(() => {
                const entry = pendingSubscribes.get(reqId);
                if (entry) pendingSubscribes.delete(reqId);
                reject(new Error('subscribe_timeout'));
            }, timeoutMs);
            pendingSubscribes.set(reqId, { resolve, reject, timeoutId, connId });

            // Отправляем подписку
            sock.send(JSON.stringify(payload));
            console.info('subscribe sent, awaiting subscribed ack', payload);
        } catch (e) {
            if (timeoutId) clearTimeout(timeoutId);
            if (reqId) pendingSubscribes.delete(reqId);
            return reject(e);
        }
    });
}


// helper: render/update streaming assistant message
function _streamKeyFor(payload) {
    return payload.idempotency_key || payload.message_id || (payload.thread_id ? `thread:${payload.thread_id}` : `project:${payload.project_id}`) || Math.random().toString(36).slice(2);
}

function _createOrUpdateStreamMessage(payload) {
    const key = _streamKeyFor(payload);
    let buf = streamingBuffers.get(key);
    const delta = (payload.delta || payload.message?.delta || '') || '';
    const hasDelta = !!delta;
    const explicitPartial = payload.partial === true;
    const explicitFinal = payload.complete === true;

    const isFinal = explicitFinal;
    const isPartial = explicitPartial || (hasDelta && !explicitFinal);

    if (!buf) {
        // создаём DOM-плейсхолдер оптимистично
        const msg = {
            text_response: '',
            tools: payload.tools || [],
            project_id: payload.project_id || payload.message?.project_id || null,
            thread_id: payload.thread_id || payload.message?.thread_id || null,
            idempotency_key: payload.idempotency_key || null,
            __streaming: true,
        };
        // сразу добавляем в UI (локально) — appendMessage вернёт DOM элемент
        const createdAt = payload.created_at || Date.now();
        const el = appendMessage(msg, 'assistant', createdAt);
        // сохраняем ссылку на элемент, чтобы обновлять
        buf = { text: '', el, lastUpdate: Date.now(), timeoutId: null };
        streamingBuffers.set(key, buf);
    }

    // обновляем буфер и UI
    try {
        buf.text += delta;
        buf.lastUpdate = Date.now();

        // обновляем DOM элемент (быстрое частичное обновление)
        if (buf.el) {
            try {
                const content = buf.el.querySelector('.message-text') || buf.el.querySelector('.message-content') || buf.el;
                if (content) {
                    // безопасно обновляем либо заменяем текстовый узел
                    let textNode = content.querySelector('.message-text') || null;
                    if (!textNode) {
                        const sp = document.createElement('span');
                        sp.className = 'message-text';
                        sp.textContent = buf.text;
                        content.insertBefore(sp, content.firstChild);
                    } else {
                        textNode.textContent = buf.text;
                    }
                }
            } catch(e) { 
                console.warn('stream partial DOM update failed', e); 
            }
        }

        // если финал — завершить, заменить temp состояние, отрисовать tools и удалить буфер
        if (isFinal) {
            try {
                // при final можно заменить атрибуты и рендерить tools
                const serverText = buf.text;
                // пометим как окончательное
                if (buf.el) {
                    buf.el.classList.remove('pending','local');
                    buf.el.setAttribute('data-server-id', payload.message_id || '');
                    // обновим time, attachments и т.д.
                    const timeSpan = buf.el.querySelector('.message-time');
                    if (timeSpan) timeSpan.textContent = new Date(payload.created_at || Date.now()).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'});
                }
                // если пришли инструменты — отрисовать
                if (Array.isArray(payload.tools) && payload.tools.length) {
                    try { renderToolBlockUnderMessage(buf.el, payload.tools, payload.project_id || 'global', { autoPin: true, temp: false }); }
                    catch(e){ console.warn('render tools after stream final failed', e); }
                }
            } catch(e) { 
                console.warn('stream finalize failed', e); 
            }
            // cleanup
            if (buf.timeoutId) clearTimeout(buf.timeoutId);
            streamingBuffers.delete(key);
        } else {
            // продлим таймер очистки "зависшего" стрима
            if (buf.timeoutId) clearTimeout(buf.timeoutId);
            buf.timeoutId = setTimeout(() => {
                try { streamingBuffers.delete(key); } catch(e) {}
            }, STREAM_INACTIVITY_TIMEOUT);
        }
    } catch(e) {
        console.warn('createOrUpdateStreamMessage failed', e);
    }
}

// уменьшение ложных missed_pongs при сворачивании вкладки
try {
    document.addEventListener('visibilitychange', () => {
        try {
            const s = window.__lastSocket;
            if (document.hidden) {
                try { clearSocketHeartbeat(s); } catch(_) {}
            } else {
                if (s && s.readyState === WebSocket.OPEN) startSocketHeartbeat(s);
            }
        } catch(e) {}
    });
} catch(e) {}


export function setLastProjectId(val) { _lastProjectId = val || null; }
export function getLastProjectId() { return _lastProjectId; }
export function setLastThreadId(val) { _lastThreadId = val || null; }
export function getLastThreadId() { return _lastThreadId; }


function pushToUIBatch(msg, role, createdAt) {
    if (role === 'assistant' && isEmptyAssistantMessage(msg)) {
        console.debug('pushToUIBatch: drop empty assistant msg', msg);
        return;
    }

    uiBatch.push({ msg, role, createdAt });
    if (!uiFlushPending) {
        uiFlushPending = true;
        requestAnimationFrame(() => {
            uiFlushPending = false;
            const batch = uiBatch;
            uiBatch = [];
            for (const it of batch) {
                try {
                    const el = appendMessage(it.msg, it.role, it.createdAt);
                    try {
                        if (el && it.msg && Array.isArray(it.msg.tools) && it.msg.tools.length) {
                            renderToolBlockUnderMessage(el, it.msg.tools, it.msg.project_id || it.msg.project || 'global', { autoPin: true, temp: !!it.msg.__local });
                        }
                    } catch(e) { 
                        console.warn('renderToolBlockUnderMessage failed', e); 
                    }
                } catch(e) {
                    console.warn(e);
                }
            }
        });
    }
}


function bufferKeyFor({thread, project}) {
    if (thread) return `thread:${thread}`;
    if (project) return `project:${project}`;
    return null;
}


function pushIncomingBuffer(key, payload) {
    if (!key) return;
    const arr = incomingBuffer.get(key) || [];
    if (arr.length >= MAX_INCOMING_PER_KEY) arr.shift();
    arr.push({ ts: Date.now(), payload });
    incomingBuffer.set(key, arr);
    incomingIndex.set(key, Date.now());
    if (incomingIndex.size > MAX_INCOMING_KEYS) {
        const entries = Array.from(incomingIndex.entries()).sort((a,b) => a[1] - b[1]);
        const removeCount = incomingIndex.size - MAX_INCOMING_KEYS;
        for (let i=0; i<removeCount; i++){
            const keyToRemove = entries[i][0];
            incomingBuffer.delete(keyToRemove);
            incomingIndex.delete(keyToRemove);
        }
    }
}


export function deliverBufferedMessagesFor(threadOrProjectId) {
    if (!threadOrProjectId) return;

    const keys = [];
    if (typeof threadOrProjectId === 'string' && (threadOrProjectId.startsWith('thread:') || threadOrProjectId.startsWith('project:'))) {
        keys.push(threadOrProjectId);
    } else {
        keys.push(`thread:${threadOrProjectId}`, `project:${threadOrProjectId}`);
    }

    for (const k of keys) {
        const arr = incomingBuffer.get(k) || [];
        if (!arr.length) continue;

        incomingBuffer.delete(k);
        incomingIndex.delete(k);
        for (const entry of arr) {
            try {
                const p = entry.payload;
                const msg = p.message || p;
                msg.tools = msg.tools || p.tools || [];
                const ROLE_MAP = { 
                    ai:'assistant', 
                    assistant:'assistant', 
                    bot:'assistant', 
                    user:'user', 
                    customer:'user', 
                    client:'user', 
                    system:'system' 
                };
                let role = (p.role && ROLE_MAP[p.role]) || (p.type === 'ai_response' ? 'assistant' : (p.type === 'user_message' ? 'user' : 'assistant'));
                const createdAt = p.created_at || Date.now();
                pushToUIBatch(msg, role, createdAt);
            } catch(e){ 
                console.warn('deliverBufferedMessagesFor error', e); 
            }
        }
    }
}


// Helper: clear heartbeat timers associated with a socket
function clearSocketHeartbeat(s) {
    try {
        if (!s) {
            console.info('clearSocketHeartbeat called with null/undefined', Date.now());
            return;
        }
        console.info('clearSocketHeartbeat for', s.__connectId, Date.now());
        if (s.__hbInterval) { clearInterval(s.__hbInterval); s.__hbInterval = null; }
        if (s.__hbTimeout)  { clearTimeout(s.__hbTimeout);  s.__hbTimeout  = null; }
        s.__missedPongs = 0;
    } catch(e) { 
        console.warn('clearSocketHeartbeat failed', e); 
    }
}


// start heartbeat for a given socket instance
function startSocketHeartbeat(s) {
    try {
        if (!s) {
            console.warn('startSocketHeartbeat called with null/undefined', Date.now());
            return;
        }

        const connId = s.__connectId || 'no_connect_id';
        console.info('startSocketHeartbeat for', connId, Date.now());

        clearSocketHeartbeat(s);
        s.__missedPongs = 0;
        s.__hbInterval = setInterval(() => {
            try {
                if (!s || s.readyState !== WebSocket.OPEN) return;
                try { 
                    s.send(JSON.stringify({ type: 'ping' }));
                    console.info('ping sent for', connId, Date.now());
                } catch(e){ 
                    console.warn('send ping failed', e); 
                }

                // schedule timeout for pong
                if (s.__hbTimeout) { clearTimeout(s.__hbTimeout); s.__hbTimeout = null; }
                s.__hbTimeout = setTimeout(() => {
                    try {
                        s.__missedPongs = (s.__missedPongs || 0) + 1;
                        console.warn('Missed pong #', s.__missedPongs, 'for connId=', connId);
                        if (s.__missedPongs >= MAX_MISSED_PONGS) {
                            console.error('Missed too many pongs for connId=', connId, '; closing socket');
                            try { if (s && (s.readyState === WebSocket.OPEN || s.readyState === WebSocket.CONNECTING)) s.close(4000, 'missed_pongs'); } catch(e) {}
                        }
                    } catch(e) { 
                        console.warn('heartbeat timeout handler failed', e); 
                    }
                }, PONG_WAIT_MS);
            } catch(e) { 
                console.warn('heartbeat interval error', e); 
            }
        }, PING_INTERVAL_MS);
    } catch(e) { 
        console.warn('startSocketHeartbeat failed', e); 
    }
}


export async function closeSocket() {
    try {
        _manualClose = true;
        if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
            try { 
                socket.close(4000, 'missed_pongs'); 
            } catch (e) { 
                console.warn('closeSocket: close() threw', e); 
            }
        }
    } catch (e) {
        console.warn('closeSocket error', e);
    } finally {
        try {
            for (const [k, buf] of streamingBuffers.entries()) {
                try {
                    if (buf.timeoutId) clearTimeout(buf.timeoutId);
                    if (buf.el) {
                        buf.el.classList.remove('pending');
                        buf.el.classList.add('failed');
                    }
                } catch(e) {}
            }
            streamingBuffers.clear();
        } catch(e) { 
            console.warn('cleanup streamingBuffers failed', e); 
        }

        if (socket) clearSocketHeartbeat(socket);
        try { socket = null; } catch(e) {}
        try { window.__lastSocket = null; } catch(e) {}

        for (const [k, ph] of queuedAckPlaceholders.entries()) {
            try { ph.reject(new Error('socket_closed')); } catch(_) {}
        }
        queuedAckPlaceholders.clear();

        for (const [k, cb] of ackCallbacks.entries()) {
            try {
                clearTimeout(cb.timeoutId);
                cb.reject(new Error('socket_closed'));
            } catch(e) {}
        }
        ackCallbacks.clear();

        // отклоняем незавершённый openPromise, но с понятным кодом ошибки
        if (openReject) {
            try { openReject(new Error('socket_closed_by_user')); } catch(e) {}
            openResolve = openReject = null;
            openPromise = null;
        }
    }
}


function sendRaw(payload) {
    try {
        if (socket && socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify(payload));
            return true;
        }
    } catch (e) {
        console.warn('sendRaw error', e);
    }
    return false;
}


export function makeIdempotencyKey() {
    return 'c_' + Date.now() + '_' + Math.random().toString(36).slice(2,9);
}


export async function sendMessage(text, attachments = [], agentId = null, customerId = null, projectId = null, threadId = null, timeoutMs = 25000, externalIdempotencyKey = null) {
    if (!text && (!attachments || attachments.length === 0)) {
        return Promise.reject(new Error('empty_message'));
    }

    const normAtts = (attachments || []).map(att => {
        if (att && typeof att === 'object' && att.url) {
            return {
                url: att.url,
                name: att.name || (att.file && att.file.name) || (att.url.split('/').pop().split('?')[0]),
                type: att.type || (att.url || '').split('.').pop().toLowerCase()
            };
        }
        if (typeof att === 'string') {
            const url = att;
            const raw = url.split('/').pop().split('?')[0];
            return { url, name: decodeURIComponent(raw), type: (raw.split('.').pop() || '').toLowerCase() };
        }
        return null;
    }).filter(a => a && a.url);

    // Используем внешний ключ если передан, иначе генерируем
    const idempotencyKey = externalIdempotencyKey || makeIdempotencyKey();
    const payload = { 
        type: 'user_message',
        message: { 
            text_response: text, 
            attachments: normAtts, 
            idempotency_key: idempotencyKey,
        }, 
    };
    if (agentId) payload.agent_id = agentId;
    if (customerId) payload.customer_id = customerId;

    const pid = projectId || _lastProjectId;
    if (!pid && !threadId) return Promise.reject(new Error('no_project'));
    payload.project_id = pid;
    if (threadId) payload.thread_id = threadId;
    else if (_lastThreadId) payload.thread_id = _lastThreadId;

    // Подготовим промис-ожидание ACK
    let ackResolve, ackReject; 
    const ackPromise = new Promise((res, rej) => { ackResolve = res; ackReject = rej; });
    
    // Сохраняем placeholder — без timeoutId
    // queuedAckPlaceholders.set(idempotencyKey, { resolve: ackResolve, reject: ackReject, timeoutId: null, queued: false, timeoutMs });
    queuedAckPlaceholders.set(idempotencyKey, { resolve: ackResolve, reject: ackReject, timeoutId: null, timeoutMs });

    // snapshot для очереди
    const snapshot = Object.assign({}, payload, {
        __snapshot_project_id: payload.project_id || null,
        __snapshot_thread_id: payload.thread_id || null
    });

    console.log("WS SEND payload:", payload);

    if (!sendRaw(payload)) {
        if (pendingQueue.length >= MAX_PENDING) pendingQueue.shift();
        pendingQueue.push(snapshot);
        showNotification("Сообщение поставлено в очередь - ожидается соединение");
    } else {
        // отправлено немедленно — создаём таймер и переносим в ackCallbacks
        const cb = queuedAckPlaceholders.get(idempotencyKey);
        const connId = socket && socket.__connectId ? socket.__connectId : null;
        if (!cb) {
            console.warn('sendMessage: placeholder missing for', idempotencyKey);
            const to = setTimeout(() => {
                const existing = ackCallbacks.get(idempotencyKey);
                if (existing && existing.connId === connId) {
                    ackCallbacks.delete(idempotencyKey);
                    try { existing.reject(new Error('ack_timeout')); } catch(e) {}
                }
            }, timeoutMs);
            ackCallbacks.set(idempotencyKey, { resolve: ackResolve, reject: ackReject, timeoutId: to, connId });
        } else {
            const to = setTimeout(() => {
            const cb2 = ackCallbacks.get(idempotencyKey);
            if (cb2 && cb2.connId === connId) {
                ackCallbacks.delete(idempotencyKey);
                try { cb2.reject(new Error('ack_timeout')); } catch(e) {}
            }
            }, timeoutMs);
            ackCallbacks.set(idempotencyKey, { resolve: cb.resolve, reject: cb.reject, timeoutId: to, connId });
            queuedAckPlaceholders.delete(idempotencyKey);
        }
    }
    return ackPromise;
}


// graceful close helper
async function gracefulCloseSocket(prevSocket, timeoutMs = 3000) {
    if (!prevSocket) return;
    try {
        if (prevSocket.readyState === WebSocket.CLOSING || prevSocket.readyState === WebSocket.CLOSED) return;
        const p = new Promise(resolve => {
            const onClose = () => {
                prevSocket.removeEventListener('close', onClose);
                resolve(true);
            };
            prevSocket.addEventListener('close', onClose);
            try { prevSocket.close(1000, 'reconnect'); } catch (e) { try { prevSocket.close(); } catch(_) {} }
            setTimeout(() => resolve(false), timeoutMs);
        });
        await p;
    } catch (e) {}
}


async function connectWebSocket(agentId, testMode = false, projectId = null, threadId = null) {
    // const params = new URLSearchParams(location.search);
    // const agentId = params.get('agent_id');
    // const testMode = params.get('test') === '1' || params.get('test') === 'true';
    if (openPromise) try { await openPromise; } catch(e) {}

    // normalize requested params
    const reqAgent = agentId || _lastAgentId || null;
    const reqProject = projectId || _lastProjectId || null;
    const reqThread = threadId || _lastThreadId || null;

    // debounce rapid repeated connect calls (short window)
    const now = Date.now();
    if (_lastConnectRequestTs && (now - _lastConnectRequestTs) < _connectDebounceMs) {
        if (reqAgent === _requestedAgent && reqProject === _requestedProject && reqThread === _requestedThread) {
            return openPromise || Promise.resolve(socket && socket.readyState === WebSocket.OPEN);
        }
    }

    _lastConnectRequestTs = now;
    _requestedAgent = reqAgent; 
    _requestedProject = reqProject; 
    _requestedThread = reqThread;

    if (_connectLock) {
        console.info('connectWebSocket: another connect in progress, skipping');
        return openPromise || Promise.resolve(false);
    }

    // Попытка переиспользовать уже открытый socket — отправить subscribe вместо создания нового.
    // Снижает churn при быстром переключении проектов/тредов.
    try {
        if (socket && socket.readyState === WebSocket.OPEN) {
            if (reqAgent === _connectedAgentId && reqProject === _connectedProjectId &&
                (reqThread === _connectedThreadId || (!reqThread && !_connectedThreadId))) {
                    return openPromise || Promise.resolve(true);
            }

            try {
                // отправляем subscribe и ждём server ack (`subscribed`), _sendSubscribeAndWait привяжет запрос к connId
                const subPayload = await _sendSubscribeAndWait(socket, reqProject, reqThread);
                return openPromise || Promise.resolve(subPayload || true);
            } catch (e) {
                console.warn('reuse-subscribe failed, will create new socket', e);
            }
        }
    } catch (e) {
        console.warn('reuse-subscribe check error', e);
    }

    if (openPromise && reqAgent === _lastAgentId && reqProject === _lastProjectId && reqThread === _lastThreadId) {
        return openPromise;
    }

    // сбрасываем флаг manualClose - инициируем новое подключение
    _manualClose = false;

    // если есть незавершённый openPromise - отбросим/пересоздадим
    if (openPromise) {
        try { openReject && openReject(new Error('reconnecting')); } catch(e) {}
        openPromise = openResolve = openReject = null;
    }

    // persist last requested values used by lower-level code
    if (agentId) _lastAgentId = agentId;
    if (projectId) _lastProjectId = projectId;
    if (threadId) _lastThreadId = threadId;

    openPromise = new Promise((resolve, reject) => { openResolve = resolve; openReject = reject; });

    const qp = [];
    if (_lastAgentId) qp.push(`agent_id=${encodeURIComponent(_lastAgentId)}`);
    if (_lastProjectId) qp.push(`project_id=${encodeURIComponent(_lastProjectId)}`);
    if (_lastThreadId) qp.push(`thread_id=${encodeURIComponent(_lastThreadId)}`);
    if (testMode) qp.push('test=1');

    // replace simple socket.close() with an explicit close + wait
    if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
        const prev = socket;
        await gracefulCloseSocket(prev, 3000);
    }

    if (socket) clearSocketHeartbeat(socket);

    // helper: wait until #chat-app has project/thread ids or timeout
    async function waitForUiProjectReady(expectedProject, expectedThread, timeoutMs = 3000, pollMs = 120) {
        const start = Date.now();
        while (Date.now() - start < timeoutMs) {
            const app = document.querySelector('#chat-app');
            if (app) {
                const pid = app.dataset.projectId || null;
                const tid = app.dataset.threadId || null;
                // если ожидаем конкретный project/thread — ждём пока они появятся,
                // иначе считаем готовым как только есть любой projectId
                if (expectedProject) {
                    if (pid === expectedProject) return true;
                } else if (expectedThread) {
                    if (tid === expectedThread) return true;
                } else {
                    if (pid || tid) return true;
                }
            }
            await new Promise(r => setTimeout(r, pollMs));
        }
        return false;
    }

    // небольшая попытка дождаться, пока UI и данные проекта загрузятся — уменьшает гонки
    try {
        // ждём только если у нас есть запрошенный project/thread и UI ещё не установил их
        const activePid = document.querySelector('#chat-app')?.dataset.projectId || null;
        const activeTid = document.querySelector('#chat-app')?.dataset.threadId || null;
        if ((reqProject && !activePid) || (reqThread && !activeTid)) {
            const ready = await waitForUiProjectReady(reqProject, reqThread, 2500, 150);
            if (!ready) console.info('connectWebSocket: project/thread not ready after wait, proceeding anyway');
        }
    } catch(e) {
        console.warn('waitForUiProjectReady failed', e);
    }

    // --- создаём новый socket, с привязкой id (чтобы игнорировать старые callbacks) ---
    const protocol = location.protocol === 'https:' ? 'wss://' : 'ws://';
    const wsPath = '/ws/agent' + (qp.length ? '?' + qp.join('&') : '');
    _connectLock = true;

    let ws;
    try {
        ws = new WebSocket(protocol + location.host + wsPath);
    } catch (e) {
        _connectLock = false;
        console.error('WebSocket constructor failed', e);

        // Отклоняем обещание открытия, если оно есть
        if (openReject) {
            try { openReject(e); } catch(_) {}
            openResolve = openReject = null;
            openPromise = null;
        }
        return Promise.reject(e);
    }

    // сразу делаем этот ws "глобальным" и помечаем его id
    socket = ws;
    const myConnectId = Date.now() + '_' + Math.random().toString(36).slice(2,8);
    socket.__connectId = myConnectId;
    _currentOpeningId = myConnectId;
    const _effectiveTestMode = !!testMode;

    // ВСПОМОГАТЕЛЬ: быстрое сравнение — принадлежит ли событие этому соединению
    function isStale(conn) {
        return (!conn || socket !== conn || conn.__connectId !== myConnectId);
    }

    socket.onopen = function () {
        if (isStale(this)) return;

        _connectLock = false;
        reconnectAttempts = 0;
        window.__wsOpenCount++;
        try { window.__lastSocket = socket; } catch(e) {}
        console.info('WS opened, total opens:', window.__wsOpenCount, 'agent=', _lastAgentId, 'proj=', _lastProjectId, 'thread=', _lastThreadId);

        const mySocket = this;
        setTimeout(() => startSocketHeartbeat(mySocket), 250);

        // per-open subscribe result container
        let subscribeResultForOpen = null;

        // after starting heartbeat and draining queue
        (async () => {
            try {
                // посылка subscribe с ожиданием ack (используем _lastProjectId/_lastThreadId)
                if (_lastProjectId || _lastThreadId) {
                    try {
                        subscribeResultForOpen = await _sendSubscribeAndWait(socket, _lastProjectId, _lastThreadId);
                    } catch(subErr) {
                        console.warn('subscribe ack not received on open, fallback to local state', subErr);
                    }
                }
                
                // Drain pendingQueue: после subscribe (или если subscribe failed we still may want to send queued items)
                while (pendingQueue.length) {
                    const item = pendingQueue.shift();
                    if (!item) continue;

                    // восстановление snapshot
                    if (!item.project_id && item.__snapshot_project_id) item.project_id = item.__snapshot_project_id;
                    if (!item.thread_id && item.__snapshot_thread_id) item.thread_id = item.__snapshot_thread_id;
                    
                    // Определяем idempotency_key
                    const key = item.message?.idempotency_key || item.idempotency_key || (item.message && item.message.idempotency_key);
                    if (key && queuedAckPlaceholders.has(key)) {
                        const cb = queuedAckPlaceholders.get(key);
                        if (cb) {
                            queuedAckPlaceholders.delete(key);

                            const connId = (socket && socket.__connectId) ? socket.__connectId : myConnectId;
                            const timeoutMsLocal = (cb && cb.timeoutMs) ? cb.timeoutMs : 25000;
                            const to = setTimeout(() => {
                                const existing = ackCallbacks.get(key);
                                if (existing && existing.connId === connId) {
                                    ackCallbacks.delete(key);
                                    try { existing.reject(new Error('ack_timeout')); } catch (e) {}
                                }
                            }, timeoutMsLocal);

                            // устанавливаем ожидание ACK
                            ackCallbacks.set(key, { resolve: cb.resolve, reject: cb.reject, timeoutId: to, connId });
                        }
                    }

                    try {
                        const clean = Object.assign({}, item);
                        delete clean.__snapshot_project_id;
                        delete clean.__snapshot_thread_id;
                        sendRaw(clean);
                    } catch(e) { 
                        console.warn('drain failed', e); 
                    }
                }
            } catch(e) {
                console.warn('post-open subscribe flow failed', e);
            } finally {
                if (openResolve && _currentOpeningId === myConnectId) {
                    try { openResolve(subscribeResultForOpen || true); } catch(e) {}
                    openResolve = openReject = null;
                    openPromise = null;
                    _currentOpeningId = null;
                }
            }
        })();
    };

    socket.onmessage = function(event) {
        if (isStale(this)) return;

        // reset heartbeat state for this connection
        try {
            if (this.__hbTimeout) { clearTimeout(this.__hbTimeout); this.__hbTimeout = null; }
            this.__missedPongs = 0;
        } catch(e) {}

        let payload;
        try { 
            payload = JSON.parse(event.data); 
            console.info('WS IN <--', payload);
        } catch(e) { 
            console.error("WS parse error", e); 
            return; 
        }
        
        const activePid = document.querySelector('#chat-app')?.dataset.projectId || null;
        const activeThread = document.querySelector('#chat-app')?.dataset.threadId || null;

        // сразу после parse payload && before handling 'pong' etc:
        if (payload.type === 'subscribed' || payload.type === 'subscribe_error') {
            const reqId = payload.req_id;
            if (reqId && pendingSubscribes.has(reqId)) {
                const waiter = pendingSubscribes.get(reqId);
                if (waiter.connId && waiter.connId !== this.__connectId) {
                    console.info('subscribed ack for stale connection, ignoring', payload);
                    pendingSubscribes.delete(reqId);
                    clearTimeout(waiter.timeoutId);
                    return;
                }

                clearTimeout(waiter.timeoutId);
                pendingSubscribes.delete(reqId);

                if (payload.type === 'subscribed' && payload.ok) {
                    try {
                        // отметим подписку - УСТАНОВИТЬ _connectedProjectId/_connectedThreadId ТОЛЬКО ЗДЕСЬ!
                        _connectedAgentId = (payload.agent_id !== undefined) ? payload.agent_id : (_lastAgentId || _connectedAgentId);
                        _connectedProjectId = payload.project_id || _connectedProjectId;
                        _connectedThreadId = payload.thread_id || _connectedThreadId;

                        // доставим отложенные сообщения
                        try {
                            if (_connectedThreadId) deliverBufferedMessagesFor(_connectedThreadId);
                            else if (_connectedProjectId) deliverBufferedMessagesFor(_connectedProjectId);
                        } catch(e) { 
                            console.warn('deliverBufferedMessagesFor after subscribed failed', e); 
                        }

                        // оповестим ожидание (resolve)
                        waiter.resolve(payload);
                        console.info('subscribe ack received', payload);
                    } catch(e) {
                        try { waiter.reject(e); } catch(_) {}
                    }
                } else {
                    try { waiter.reject(new Error(payload.error || 'subscribe_rejected')); } catch(e) {}
                }
            } else {
                console.info('Received subscribed/subscribe_error with unknown req_id', payload);
            }
            return;
        }

        if (payload.type === 'pong') {
            console.info('pong received for', this.__connectId, Date.now());
            return;
        }

        const aiHasDelta = !!(payload.delta || payload.message?.delta);
        const aiExplicitPartial = payload.partial === true;
        const aiExplicitFinal = payload.complete === true;
        const aiIsPartial = aiExplicitPartial || (aiHasDelta && !aiExplicitFinal);

        if (payload.type === 'ai_response' && (aiIsPartial || aiExplicitFinal || aiHasDelta)) {
            _createOrUpdateStreamMessage(payload);
            if (aiIsPartial && !aiExplicitFinal) return;
        }

        if (payload.error) { 
            pushToUIBatch({ text_response: payload.error }, 'error', Date.now()); 
            return; 
        }

        // dedupe by idempotency_key or fallback key
        const dedupeKey = (payload.idempotency_key || payload.message?.idempotency_key || (payload.message && payload.message.text_response && (payload.type + ':' + payload.message.text_response.slice(0,120)))) || null;
        if (dedupeKey) {
            const last = recentMessageIds.get(dedupeKey);
            if (last && (Date.now() - last) < RECENT_MSG_TTL) {
                console.info('Duplicate incoming ignored:', dedupeKey);
                return;
            }
            recentMessageIds.set(dedupeKey, Date.now());
            if (recentMessageIds.size > RECENT_MSG_MAX) {
                const entries = Array.from(recentMessageIds.entries()).sort((a,b)=>a[1]-b[1]);
                const removeCount = Math.floor(entries.length * 0.25) || 1;
                for (let i=0;i<removeCount;i++) recentMessageIds.delete(entries[i][0]);
            }
        }

        // Обработка ACK до буферизаци
        const ackKey = payload.idempotency_key || payload.message?.idempotency_key;
        if (payload.type === 'sent_message' && ackKey) {
            console.info('WS ACK payload:', payload);

            const key = ackKey;
            const ackProject = payload.project_id || payload.message?.project_id || null;
            const ackThread = payload.thread_id || payload.message?.thread_id || null;

            // Обновляем кэш
            const serverMsgRaw = (payload.message) ? payload.message : payload;
            const normalized = {
                id: serverMsgRaw.id || serverMsgRaw.message_id || null,
                text_response: serverMsgRaw.text_response || serverMsgRaw.content || serverMsgRaw.text || '',
                attachments: serverMsgRaw.attachments || serverMsgRaw.files || serverMsgRaw.images || [],
                tools: serverMsgRaw.tools || payload.tools || [],
                project_id: serverMsgRaw.project_id || payload.project_id || null,
                thread_id: serverMsgRaw.thread_id || payload.thread_id || null,
                idempotency_key: serverMsgRaw.idempotency_key || payload.idempotency_key || null
            };

            // Попыемся доставить отложенные сообщения, если подписка ещё не установлена
            try {
                if (!_connectedThreadId && ackThread) {
                    try { 
                        deliverBufferedMessagesFor(`thread:${ackThread}`); 
                    } catch(e){ 
                        console.warn('deliverBufferedMessagesFor(thread) failed', e); 
                    }
                }
                if (!_connectedProjectId && ackProject) {
                    try { 
                        deliverBufferedMessagesFor(`project:${ackProject}`); 
                    } catch(e){ 
                        console.warn('deliverBufferedMessagesFor(project) failed', e); 
                    }
                }
            } catch(e) {
                console.warn('deliverBufferedMessagesFor on ack failed', e);
            }

            // если ACK для другого project/thread - буферизуем
            const destinationMatches = (ackProject && ackProject === activePid) || (ackThread && ackThread === activeThread);
            if (destinationMatches) {
                // синхронизируем внутренние connected id с UI — чтобы дальнейшие сообщения
                // для этой сессии доставлялись прямо в текущий чат
                _connectedProjectId = ackProject || _connectedProjectId;
                _connectedThreadId = ackThread || _connectedThreadId;
            } 

            if (!destinationMatches) {
                try { 
                    const cacheProjectId = ackProject || null;
                    if (cacheProjectId) replaceLocalMessageInCache(cacheProjectId, key, normalized); 
                } catch(e) { console.warn(e); }
                pushIncomingBuffer(bufferKeyFor({ project: ackProject, thread: ackThread }), payload);
                return;
            }

            // обычное поведение: clear pending placeholder, удалить локальный элемент и вставить серверную версию
            const cb = ackCallbacks.get(key);
            if (cb) {
                try {
                    clearTimeout(cb.timeoutId);
                    cb.resolve(payload);
                } catch(e) {}
                ackCallbacks.delete(key);
            }

            // Попытки найти локальный pending элемент
            let localEl = document.querySelector(`.chat-message.user[data-idempotency="${key}"][data-local="1"]`)
                || document.querySelector(`.chat-message[data-idempotency="${key}"][data-local="1"]`);

            // подготовим related blocks и serverId
            let relatedBlocks = [];
            let didReplaceInDom = false;
            const serverId = normalized.id || payload.id || (payload.message && payload.message.id) || null;
            
            try {
                relatedBlocks = Array.from(document.querySelectorAll(`.tool-block[data-related-id="${key}"]`));
                if (localEl) {
                    const elProject = localEl.getAttribute('data-project-id') || null;
                    const elThread = localEl.getAttribute('data-thread-id') || null;
                    const belongsToCurrent = (
                        (!elThread && !activeThread && (elProject ? elProject === activePid : true))
                        || (elThread && elThread === activeThread)
                        || (!elProject && !activePid)
                    );

                    if (!belongsToCurrent) {
                        console.info('Local pending element exists but belongs to other convo — skipping DOM removal', key);
                    } else {
                        try {
                            localEl.classList.remove('local','pending','failed');
                            localEl.removeAttribute('data-local');

                            // Ставим server id / idempotency
                            if (serverId) localEl.setAttribute('data-server-id', serverId);
                            if (normalized.idempotency_key) localEl.setAttribute('data-idempotency', normalized.idempotency_key);

                            // Обновим текст
                            const textSpan = localEl.querySelector('.message-text');
                            if (textSpan) {
                                textSpan.textContent = normalized.text_response || '';
                            } else if (normalized.text_response) {
                                const newText = document.createElement('span');
                                newText.className = 'message-text';
                                newText.textContent = normalized.text_response;
                                const contentDiv = localEl.querySelector('.message-content') || localEl;
                                contentDiv.insertBefore(newText, contentDiv.firstChild);
                            }
                            
                            // Простая замена attachments
                            try {
                                if (Array.isArray(normalized.attachments) && normalized.attachments.length) {
                                    const contentDiv = localEl.querySelector('.message-content');
                                    Array.from(contentDiv.querySelectorAll('.message-image, .message-video, .file-block, .audio-message')).forEach(n => n.remove());
                                    normalized.attachments.forEach(att => {
                                        const f = document.createElement('div');
                                        f.className = 'file-block';
                                        f.textContent = att.name || (att.url || '').split('/').pop();
                                        f.onclick = () => window.open(att.url, '_blank');
                                        contentDiv.appendChild(f);
                                    });
                                }
                            } catch(e) { 
                                console.warn('update attachments failed', e); 
                            }

                            // Обновим временную метку
                            const timeSpan = localEl.querySelector('.message-time');
                            const createdAt = payload.created_at || Date.now();
                            if (timeSpan) timeSpan.textContent = new Date(createdAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

                            // Удалим связанные tool-blocks, если они есть
                            relatedBlocks.forEach(n => n.remove());

                            didReplaceInDom = true;

                            // если сервер вернул tools - отрисуем их под этим сообщением
                            try {
                                if (Array.isArray(normalized.tools) && normalized.tools.length) {
                                    try {
                                        renderToolBlockUnderMessage(localEl, normalized.tools, normalized.project_id || normalized.project || 'global', { autoPin: true, temp: false });
                                    } catch (e) {
                                        console.warn('renderToolBlockUnderMessage after replace failed', e);
                                    }
                                }
                            } catch(e) { 
                                console.warn('post-replace render tools failed', e);
                            }
                        } catch (e) {
                            console.warn('Failed to replace/update local element in-place, falling back to remove', e);
                            try { relatedBlocks.forEach(n => n.remove()); } catch(_) {}
                            try { localEl.remove(); } catch(_) {}
                        }
                    }
                } else {
                    try { relatedBlocks.forEach(n => n.remove()); } catch(e2) {}
                    console.info('Local pending element not found for idempotency:', key);
                }
            } catch(e) {
                console.warn('localEl cleanup failed', e);
            }
            
            // обновим кэш и вставим в UI
            try { 
                const cacheProjectId = ackProject || activePid || null;
                if (cacheProjectId) replaceLocalMessageInCache(cacheProjectId, key, normalized);
            } catch(e) { 
                console.warn(e); 
            }

            // Только пушим в UI, если мы **не** уже обновили локальный элемент in-place
            if (!didReplaceInDom) {
                const createdAt = payload.created_at || Date.now();
                pushToUIBatch(normalized, 'user', createdAt);
            }
            return;
        }

        // Определяем thread/project для входящего сообщения
        const incomingThread = payload.thread_id || payload.message?.thread_id || payload.message?.threadId || null;
        const incomingProject = payload.project_id || payload.message?.project_id || payload.message?.projectId || null;
        const key = bufferKeyFor({ thread: incomingThread, project: incomingProject });

        // Если подписка ещё не установлена (null) - попробуем доставить отложенные сообщения для incoming ids.
        try {
            if (!_connectedThreadId && incomingThread) {
                try { deliverBufferedMessagesFor(`thread:${incomingThread}`); } catch(e) { console.warn('deliverBufferedMessagesFor(thread) failed', e); }
            }
            if (!_connectedProjectId && incomingProject) {
                try { deliverBufferedMessagesFor(`project:${incomingProject}`); } catch(e) { console.warn('deliverBufferedMessagesFor(project) failed', e); }
            }
        } catch(e) {
            console.warn('deliverBufferedMessagesFor on incoming failed', e);
        }

        // Маршрутизация на основании активного UI (dataset chat-app). Если не совпадает — буферизуем.
        if (incomingThread && activeThread && incomingThread !== activeThread) {
            pushIncomingBuffer(key, payload);
            console.info('Buffered message for other thread', key);
            return;
        }

        if (incomingProject && activePid && incomingProject !== activePid && !incomingThread) {
            const k2 = bufferKeyFor({ project: incomingProject });
            pushIncomingBuffer(k2, payload);
            return;
        }
        
        // Определяем роль
        const ROLE_MAP = {
            ai: 'assistant',
            assistant: 'assistant',
            bot: 'assistant',
            user: 'user',
            customer: 'user',
            client: 'user',
            system: 'system'
        };

        let role = (payload.role && ROLE_MAP[payload.role]) || null;
        if (!role) {
            if (payload.type === 'ai_response') role = 'assistant';
            else if (payload.type === 'user_message' || payload.type === 'sent_message') role = 'user';
            else role = 'assistant';
        }
        const msg = payload.message || payload;
        const createdAt = payload.created_at || Date.now();
        msg.tools = msg.tools || payload.tools || [];

        // Фильтр: не рендерим пустые ответы ассистента (текст, вложения, инструменты отсутствуют)
        if (role === 'assistant' && isEmptyAssistantMessage(msg)) {
            console.debug('Ignored empty assistant payload from WS', payload);
            return;
        }

        pushToUIBatch(msg, role, createdAt);
        return;
    };

    socket.onclose = function(ev) {
        _connectLock = false;
        const isCurrent = (socket === this);
        window.__wsOpenCount = Math.max(0, (window.__wsOpenCount || 1) - 1);
        console.info('WS closed, remaining opens:', window.__wsOpenCount, 'code=', ev?.code, 'wasClean=', ev?.wasClean);

        const code = (ev && typeof ev.code === 'number') ? ev.code : null;
        const reason = (ev && typeof ev.reason === 'string') ? ev.reason : '';
        console.log("WS закрыт, переподключение... code=", code, "reason=", reason);

        // Wake up close waiter if any (we might be waiting for this socket specifically)
        try {
            if (_closingWaitResolve) {
                try { _closingWaitResolve(); } catch(e) {}
                _closingWaitResolve = null;
                _closingWaitPromise = null;
            }
        } catch(e) {
            console.warn('error resolving closing wait', e);
        }

        // If this ws was the one that created openPromise and it's still pending, reject it.
        if (_currentOpeningId === myConnectId && openReject) {
            try { openReject(new Error('socket_closed')); } catch(e) {}
            openResolve = openReject = null;
            openPromise = null;
            _currentOpeningId = null;
        }

        // only clear global socket if it's the same instance
        if (isCurrent) {
            try { window.__lastSocket = null; } catch(e) {}
            try { clearSocketHeartbeat(this); } catch(e) { console.warn('clear heartbeat onclose failed', e); }
            socket = null;
        } else {
            // still try to clean heartbeat for the stale conn (this)
            try { clearSocketHeartbeat(this); } catch(e) {}
            console.warn('stale socket closed, not touching global socket', myConnectId);
        }

        // Очищаем streamingBuffers
        try {
            for (const [k, buf] of streamingBuffers.entries()) {
                try {
                    if (buf.timeoutId) clearTimeout(buf.timeoutId);
                    if (buf.el) {
                        buf.el.classList.remove('pending');
                        buf.el.classList.add('failed');
                    }
                } catch(_) {}
            }
            streamingBuffers.clear();
        } catch(e) { 
            console.warn('clean streamingBuffers onclose failed', e); 
        }


        // reject pending subscribe waiters tied to this connection
        for (const [rid, entry] of Array.from(pendingSubscribes.entries())) {
            try {
                if (!entry || !entry.connId || entry.connId !== myConnectId) continue;
                clearTimeout(entry.timeoutId);
                entry.reject(new Error('socket_closed'));
                pendingSubscribes.delete(rid);
            } catch(e) {}
        }

        // queuedAckPlaceholders
        for (const [k, ph] of Array.from(queuedAckPlaceholders.entries())) {
            try { ph.reject(new Error('socket_closed')); } catch(_) {}
            queuedAckPlaceholders.delete(k);
        }

        // Отклоняем все ожидания ACK - socket уже закрыт
        for (const [k, cb] of Array.from(ackCallbacks.entries())) {
            if (cb && cb.connId === myConnectId) {
                try {
                    clearTimeout(cb.timeoutId);
                    cb.reject(new Error('socket_closed'));
                } catch(e) {}
                ackCallbacks.delete(k);
            }
        }
        if (_manualClose && isCurrent) return;

        // Серверный отказ/политика — не гоняемся за reconnect бесконечно (например код 1008 = policy)
        if (code === 1008) {
            console.warn('WS закрыт сервером с кодом 1008 (policy). Прекращаем попытки reconnect.');
            showNotification('WebSocket: доступ запрещён (проверьте agent_id/права).');
            return;
        }

        // простая защита от бесконечных reconnect'ов
        const MAX_RECONNECT_ATTEMPTS = 6;
        if (reconnectAttempts >= MAX_RECONNECT_ATTEMPTS) {
            console.error('Max reconnect attempts reached; stop reconnecting.');
            showNotification('Не удалось подключиться к WebSocket — остановлено автоматическое переподключение.');
            return;
        }

        // exponential backoff и повторный connect
        const timeout = Math.min(30000, 1000 * (2 ** reconnectAttempts));
        reconnectAttempts++;
        setTimeout(() => {
            try { connectWebSocket(_lastAgentId, _effectiveTestMode, _lastProjectId, _lastThreadId); }
            catch(e) { console.warn('Reconnect attempt failed to start', e); }
        }, timeout);
    };

    socket.onerror = function(err) {
        if (isStale(this)) {
            console.warn('stale onerror ignored', myConnectId);
            return;
        }
        _connectLock = false;
        console.error("WebSocket ошибка:", err);
        try { if (socket && socket.readyState === WebSocket.OPEN) socket.close(); } catch(e) {}
    };

    return openPromise; 
}

export { connectWebSocket };
