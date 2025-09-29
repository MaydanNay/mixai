// src/modules/clients/project/public/js/projectWS/wsCore.js

import { startSocketHeartbeat, clearSocketHeartbeat } from './heartbeat.js';
import { sendSubscribeAndWait, handleSubscribeAck, rejectAllPendingSubscribesForConn } from './subscribeManager.js';
import { createOrUpdateStreamMessage, clearStreamingBuffers } from './streamingRenderer.js';
import { pushIncomingBuffer, deliverBufferedMessagesFor } from './incomingBuffer.js';
import { pushToUIBatch } from './uiBatcher.js';
import * as ackQueue from './ackQueue.js';
import { makeIdempotencyKey as _mk } from './ackQueue.js';
import { SUBSCRIBE_TIMEOUT_MS } from './constants.js';

/**
 * wsCore — держит socket и lifecycle подключения.
 * Экспорт: connectWebSocket, closeSocket, sendRaw, setLastProjectId, setLastThreadId
*/

export let socket = null;

let _connectLock = false;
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
let _lastConnectRequestTs = 0;
let _requestedAgent = null;
let _requestedProject = null;
let _requestedThread = null;
let _currentOpeningId = null;
const _connectDebounceMs = 2000;

window.__wsOpenCount = window.__wsOpenCount || 0;

export function makeIdempotencyKey() { return _mk(); }

// init ackQueue with sendRaw function and notifier
ackQueue.init({
    sendRaw: (payload) => sendRaw(payload),
    notify: (m) => { 
        try { 
            if (typeof window.showNotification === 'function') showNotification(m); 
            else console.info('notify:', m); 
        } catch(_){} 
    }
});

export function setLastProjectId(val) { _lastProjectId = val || null; }
export function getLastProjectId() { return _lastProjectId; }
export function setLastThreadId(val) { _lastThreadId = val || null; }
export function getLastThreadId() { return _lastThreadId; }

export function sendRaw(payload) {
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

export async function closeSocket() {
    try {
        _manualClose = true;
        if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
            try { socket.close(4000, 'manual_close'); } catch(e) {}
        }
    } catch(e) { 
        console.warn('closeSocket error', e); 
    }
    finally {
        try { clearSocketHeartbeat(socket); } catch(_) {}
        try { 
            socket = null; 
            window.__lastSocket = null; 
        } catch(_) {}
        try { clearStreamingBuffers(); } catch(_) {}
    }
}

async function gracefulCloseSocket(prevSocket, timeoutMs = 3000) {
    if (!prevSocket) return;
    try {
        if (prevSocket.readyState === WebSocket.CLOSING || prevSocket.readyState === WebSocket.CLOSED) return;
        const p = new Promise(resolve => {
            const onClose = () => { prevSocket.removeEventListener('close', onClose); resolve(true); };
            prevSocket.addEventListener('close', onClose);
            try { prevSocket.close(1000, 'reconnect'); } catch(e) { try { prevSocket.close(); } catch(_) {} }
            setTimeout(() => resolve(false), timeoutMs);
        });
        await p;
    } catch(e) {}
}

export async function connectWebSocket(agentId, testMode = false, projectId = null, threadId = null) {
    if (openPromise) try { await openPromise; } catch(e){}

    const reqAgent = agentId || _lastAgentId || null;
    const reqProject = projectId || _lastProjectId || null;
    const reqThread = threadId || _lastThreadId || null;

    // debounce
    const now = Date.now();
    if (_lastConnectRequestTs && (now - _lastConnectRequestTs) < _connectDebounceMs) {
        if (reqAgent === _requestedAgent && reqProject === _requestedProject && reqThread === _requestedThread) {
            return openPromise || Promise.resolve(socket && socket.readyState === WebSocket.OPEN);
        }
    }
    _lastConnectRequestTs = now;
    _requestedAgent = reqAgent; _requestedProject = reqProject; _requestedThread = reqThread;

    if (_connectLock) {
        return openPromise || Promise.resolve(false);
    }

    // try reuse via subscribe
    try {
        if (socket && socket.readyState === WebSocket.OPEN) {
            if (reqAgent === _connectedAgentId && reqProject === _connectedProjectId && (reqThread === _connectedThreadId || (!reqThread && !_connectedThreadId))) {
                return openPromise || Promise.resolve(true);
            }
            try {
                const subPayload = await sendSubscribeAndWait(socket, reqProject, reqThread);
                return openPromise || Promise.resolve(subPayload || true);
            } catch(e) { 
                console.warn('reuse-subscribe failed', e); 
            }
        }
    } catch(e) { 
        console.warn('reuse-subscribe check error', e); 
    }

    if (openPromise && reqAgent === _lastAgentId && reqProject === _lastProjectId && reqThread === _lastThreadId) {
        return openPromise;
    }

    _manualClose = false;
    if (openPromise) { 
        try { openReject && openReject(new Error('reconnecting')); } catch(e){} 
        openPromise = openResolve = openReject = null; 
    }

    if (agentId) _lastAgentId = agentId;
    if (projectId) _lastProjectId = projectId;
    if (threadId) _lastThreadId = threadId;

    openPromise = new Promise((resolve, reject) => { openResolve = resolve; openReject = reject; });

    const qp = [];
    if (_lastAgentId) qp.push(`agent_id=${encodeURIComponent(_lastAgentId)}`);
    if (_lastProjectId) qp.push(`project_id=${encodeURIComponent(_lastProjectId)}`);
    if (_lastThreadId) qp.push(`thread_id=${encodeURIComponent(_lastThreadId)}`);
    if (testMode) qp.push('test=1');

    if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
        const prev = socket;
        await gracefulCloseSocket(prev, 3000);
    }
    if (socket) clearSocketHeartbeat(socket);

    // small wait for UI readiness (optional)
    async function waitForUiProjectReady(expectedProject, expectedThread, timeoutMs = 3000, pollMs = 120) {
        const start = Date.now();
        while (Date.now() - start < timeoutMs) {
            const app = document.querySelector('#chat-app');
            if (app) {
                const pid = app.dataset.projectId || null;
                const tid = app.dataset.threadId || null;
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

    try {
        const activePid = document.querySelector('#chat-app')?.dataset.projectId || null;
        const activeTid = document.querySelector('#chat-app')?.dataset.threadId || null;
        if ((reqProject && !activePid) || (reqThread && !activeTid)) {
            const ready = await waitForUiProjectReady(reqProject, reqThread, 2500, 150);
            if (!ready) console.info('connectWebSocket: project/thread not ready after wait, proceeding anyway');
        }
    } catch(e) { 
        console.warn('waitForUiProjectReady failed', e); 
    }

    const protocol = location.protocol === 'https:' ? 'wss://' : 'ws://';
    const wsPath = '/ws/agent' + (qp.length ? '?' + qp.join('&') : '');
    _connectLock = true;

    let ws;
    try {
        ws = new WebSocket(protocol + location.host + wsPath);
    } catch(e) {
        _connectLock = false;
        if (openReject) { 
            try { openReject(e); } catch(_){} 
            openResolve = openReject = null; 
            openPromise = null; 
        }
        return Promise.reject(e);
    }

    socket = ws;
    const myConnectId = Date.now() + '_' + Math.random().toString(36).slice(2,8);
    socket.__connectId = myConnectId;
    _currentOpeningId = myConnectId;
    const _effectiveTestMode = !!testMode;

    function isStale(conn) { return (!conn || socket !== conn || conn.__connectId !== myConnectId); }

    socket.onopen = function () {
        if (isStale(this)) return;
        _connectLock = false;
        reconnectAttempts = 0;
        window.__wsOpenCount++;
        try { window.__lastSocket = socket; } catch(e) {}
        const mySocket = this;
        setTimeout(() => startSocketHeartbeat(mySocket), 250);

        // on open: try subscribe then drain pending queue (ackQueue handles drain)
        (async () => {
            let subscribeResultForOpen = null;
            try {
                if (_lastProjectId || _lastThreadId) {
                    try {
                        subscribeResultForOpen = await sendSubscribeAndWait(socket, _lastProjectId, _lastThreadId);
                    } catch(subErr) { 
                        console.warn('subscribe ack not received on open, fallback to local state', subErr); 
                    }
                }
                // drain pending queue in ackQueue
                try { ackQueue.onSocketOpen(socket); } catch(e) { console.warn('ackQueue.onSocketOpen failed', e); }
            } catch(e) { 
                console.warn('post-open subscribe flow failed', e); 
            } finally {
                if (openResolve && _currentOpeningId === myConnectId) {
                    try { openResolve(subscribeResultForOpen || true); } catch(e) {}
                    openResolve = openReject = null; openPromise = null; _currentOpeningId = null;
                }
            }
        })();
    };

    socket.onmessage = function(event) {
        if (isStale(this)) return;

        // reset heartbeat
        try { 
            if (this.__hbTimeout) { 
                clearTimeout(this.__hbTimeout); 
                this.__hbTimeout = null; 
            } 
            this.__missedPongs = 0; 
        } catch(e){}

        let payload;
        try { payload = JSON.parse(event.data); } catch(e) { console.error("WS parse error", e); return; }

        const connId = this.__connectId;
        const activePid = document.querySelector('#chat-app')?.dataset.projectId || null;
        const activeThread = document.querySelector('#chat-app')?.dataset.threadId || null;

        // handle subscribed/subscribe_error
        if (payload.type === 'subscribed' || payload.type === 'subscribe_error') {
            const handled = handleSubscribeAck(payload, connId, (ackPayload) => {
                // update connected ids when subscribed OK
                _connectedAgentId = (ackPayload.agent_id !== undefined) ? ackPayload.agent_id : (_lastAgentId || _connectedAgentId);
                _connectedProjectId = ackPayload.project_id || _connectedProjectId;
                _connectedThreadId = ackPayload.thread_id || _connectedThreadId;

                try {
                    if (_connectedThreadId) deliverBufferedMessagesFor(_connectedThreadId);
                    else if (_connectedProjectId) deliverBufferedMessagesFor(_connectedProjectId);
                } catch(e) { 
                    console.warn('deliverBufferedMessagesFor after subscribed failed', e); 
                }
            });
            if (handled) return;
        }

        if (payload.type === 'pong') { return; }

        // streaming ai responses
        const aiHasDelta = !!(payload.delta || payload.message?.delta);
        const aiExplicitPartial = payload.partial === true;
        const aiExplicitFinal = payload.complete === true;
        const aiIsPartial = aiExplicitPartial || (aiHasDelta && !aiExplicitFinal);
        if (payload.type === 'ai_response' && (aiIsPartial || aiExplicitFinal || aiHasDelta)) {
            try { createOrUpdateStreamMessage(payload); } catch(e){ console.warn(e); }
            if (aiIsPartial && !aiExplicitFinal) return;
        }

        // errors
        if (payload.error) { pushToUIBatch({ text_response: payload.error }, 'error', Date.now()); return; }

        // dedupe (simple)
        const dedupeKey = (payload.idempotency_key || payload.message?.idempotency_key || (payload.message && payload.message.text_response && (payload.type + ':' + payload.message.text_response.slice(0,120)))) || null;
        if (dedupeKey) {
        // lightweight dedupe: set on element or store map somewhere (left as exercise)
        }

        // ACK handling via ackQueue
        if (payload.type === 'sent_message' && (payload.idempotency_key || payload.message?.idempotency_key)) {
            // try let ackQueue handle it; if handled and meant for other project/thread -> pushIncomingBuffer
            ackQueue.handleAckPayload(payload, connId);
            // continue logic: if ack belongs to other convo -> buffer -> else update DOM
            const ackProject = payload.project_id || payload.message?.project_id || null;
            const ackThread = payload.thread_id || payload.message?.thread_id || null;
            const destinationMatches = (ackProject && ackProject === activePid) || (ackThread && ackThread === activeThread);
            if (!destinationMatches) {
                try { if (ackProject) replaceLocalMessageInCache(ackProject, payload.idempotency_key || payload.message?.idempotency_key, payload); } catch(e){}
                pushIncomingBuffer(`thread:${ackThread}`, payload);
                return;
            }
            // otherwise fallthrough to DOM update logic (simplified: pushToUIBatch or in-place update)
            // For brevity, delegate to UI batch as normalized object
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
            pushToUIBatch(normalized, 'user', payload.created_at || Date.now());
            return;
        }

        // route incoming by active UI; if not current convo -> buffer
        const incomingThread = payload.thread_id || payload.message?.thread_id || null;
        const incomingProject = payload.project_id || payload.message?.project_id || null;
        const bufferKey = incomingThread ? `thread:${incomingThread}` : (incomingProject ? `project:${incomingProject}` : null);

        if (incomingThread && activeThread && incomingThread !== activeThread) {
            pushIncomingBuffer(bufferKey, payload);
            return;
        }
        if (incomingProject && activePid && incomingProject !== activePid && !incomingThread) {
            pushIncomingBuffer(`project:${incomingProject}`, payload);
            return;
        }

        // determine role + push to UI
        const ROLE_MAP = { 
            ai:'assistant', 
            assistant:'assistant', 
            bot:'assistant', 
            user:'user', 
            customer:'user', 
            client:'user', 
            system:'system' 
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

        // filter empty assistant messages: assume external util available
        try {
            // isEmptyAssistantMessage could be in messageRenderer; if absent, skip
            if (role === 'assistant' && typeof window.isEmptyAssistantMessage === 'function' && window.isEmptyAssistantMessage(msg)) {
                return;
            }
        } catch(e){}

        pushToUIBatch(msg, role, createdAt);
    };

    socket.onclose = function(ev) {
        _connectLock = false;
        const isCurrent = (socket === this);
        window.__wsOpenCount = Math.max(0, (window.__wsOpenCount || 1) - 1);
        const code = (ev && typeof ev.code === 'number') ? ev.code : null;

        // wake up closing waiter if had
        try {
            // reject openPromise if this was opening socket
            if (_currentOpeningId === myConnectId && openReject) {
                try { openReject(new Error('socket_closed')); } catch(_) {}
                openResolve = openReject = null; 
                openPromise = null; 
                _currentOpeningId = null;
            }
        } catch(e){}

        if (isCurrent) {
            try { window.__lastSocket = null; } catch(e) {}
            try { clearSocketHeartbeat(this); } catch(e){}
            socket = null;
        } else {
            try { clearSocketHeartbeat(this); } catch(e){}
        }

        // cleanup streaming
        try { clearStreamingBuffers(); } catch(e) {}

        // reject pending subscribes/ack callbacks
        try { rejectAllPendingSubscribesForConn(myConnectId); } catch(e) {}
        try { ackQueue.rejectCallbacksForConn(myConnectId); } catch(e) {}

        if (_manualClose && isCurrent) return;

        if (code === 1008) { 
            try { showNotification('WebSocket: доступ запрещён'); } catch(_){} 
            return; 
        }

        const MAX_RECONNECT_ATTEMPTS = 6;
        if (reconnectAttempts >= MAX_RECONNECT_ATTEMPTS) {
            try { showNotification('Не удалось подключиться к WebSocket'); } catch(_){} 
            return;
        }
        const timeout = Math.min(30000, 1000 * (2 ** reconnectAttempts));
        reconnectAttempts++;
        setTimeout(() => {
            try { 
                connectWebSocket(_lastAgentId, _effectiveTestMode, _lastProjectId, _lastThreadId); 
            } catch(e) { 
                console.warn('Reconnect attempt failed', e); 
            }
        }, timeout);
    };

    socket.onerror = function(err) {
        if (isStale(this)) return;
        _connectLock = false;
        try { if (socket && socket.readyState === WebSocket.OPEN) socket.close(); } catch(e){}
    };

    return openPromise;
}
