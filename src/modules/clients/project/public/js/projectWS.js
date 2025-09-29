// /project/js/projectWS.js

export { 
    sendMessage as sendWSMessage,
    setLastProjectId, getLastProjectId,
    setLastThreadId, getLastThreadId,
    makeIdempotencyKey,
    deliverBufferedMessagesFor
} from '/chat/js/chat_agent/stream.js';

import { connectWebSocket as rawConnect, closeSocket as rawClose } from '/chat/js/chat_agent/stream.js';

let _connectPromise = null;
let _currentAgentId = null;
let _currentProjectId = null;
let _currentThreadId = null;
let _connected = false;
let _statusListeners = new Set();

export async function closeWebSocket() {
    try { await rawClose(); } catch (e) { console.warn('rawClose failed', e); }
    _connected = false;
    _currentAgentId = null;
    _currentProjectId = null;
    _currentThreadId = null;
    _connectPromise = null;
    notifyStatusChange(false);
}

export function isConnected() {
    return !!_connected;
}

// UI может подписаться на изменения статуса
export function onStatusChange(cb) {
    if (typeof cb !== 'function') return () => {};
    _statusListeners.add(cb);
    return () => _statusListeners.delete(cb);
}

function notifyStatusChange(connected) {
    try {
        for (const cb of Array.from(_statusListeners)) {
            try { cb(connected); } catch (e) { console.warn('status listener failed', e); }
        }
    } catch (e) {}
}


export async function connectWebSocket(agentId, force = false, projectId = null, threadId = null) {
    if (!projectId && !threadId) {
        console.info('connectWebSocket: no project/thread provided — postponing connect until project loaded');
        return Promise.resolve();
    }
    if (!force && _connected && _currentAgentId === agentId && _currentProjectId === projectId && _currentThreadId === threadId) {
        return Promise.resolve();
    }

    // если уже идет подключение - возвращаем тот же промис
    if (_connectPromise && !force) return _connectPromise;

    // если форсим и уже есть подключение — закрываем старое
    if (force && _connected) try { await closeWebSocket(); } catch (e) {}

    // === NEW: reuse existing open socket by sending subscribe instead of reconnect ===
    try {
        const sock = window.__lastSocket;
        if (!force && sock && sock.readyState === WebSocket.OPEN) {
            try {
                const subscribedPayload = await rawConnect(agentId, false, projectId, threadId);
                const confirmedProject = (subscribedPayload && subscribedPayload.project_id) ? subscribedPayload.project_id : (projectId || null);
                const confirmedThread = (subscribedPayload && subscribedPayload.thread_id) ? subscribedPayload.thread_id : (threadId || null);

                _connected = true;
                _currentAgentId = agentId;
                _currentProjectId = confirmedProject;
                _currentThreadId = confirmedThread;
                notifyStatusChange(true);
                return Promise.resolve(subscribedPayload || true);
            } catch (e) {
                console.warn('subscribe via reuse failed, falling back to rawConnect', e);
            }
        }
    } catch(e) {
        console.warn('reuse-subscribe check failed', e);
    }

    _connectPromise = (async () => {
        try {
            const res = await rawConnect(agentId, false, projectId, threadId);
            const confirmedProject = (res && typeof res === 'object' && ('project_id' in res)) ? res.project_id : undefined;
            const confirmedThread = (res && typeof res === 'object' && ('thread_id' in res)) ? res.thread_id : undefined;
           
            _connected = true;
            _currentAgentId = agentId;

            // Устанавливаем current если сервер подтвердил подписку
            if (confirmedProject !== undefined) _currentProjectId = confirmedProject;
            if (confirmedThread !== undefined)  _currentThreadId  = confirmedThread;

            notifyStatusChange(true);
            return res || true;
        } catch (err) {
            _connected = false;
            notifyStatusChange(false);
            throw err;
        } finally {
            _connectPromise = null;
        }
    })();

    return _connectPromise;
}

// Состояния подключения
export function getConnectionState() {
    return {
        agentId: _currentAgentId,
        projectId: _currentProjectId,
        threadId: _currentThreadId,
        connected: _connected
    };
}