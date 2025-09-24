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

    _currentAgentId = agentId;
    _currentProjectId = projectId;
    _currentThreadId = threadId;

    // === NEW: reuse existing open socket by sending subscribe instead of reconnect ===
    try {
        const sock = window.__lastSocket;
        if (!force && sock && sock.readyState === WebSocket.OPEN) {
            try {
                const subscribePayload = { type: 'subscribe', project_id: projectId || null, thread_id: threadId || null };
                sock.send(JSON.stringify(subscribePayload));
                _connected = true;
                notifyStatusChange(true);

                // update current state
                _currentAgentId = agentId;
                _currentProjectId = projectId;
                _currentThreadId = threadId;

                return Promise.resolve();
            } catch (e) {
                console.warn('Failed to send subscribe on existing socket, falling back to rawConnect', e);
            }
        }
    } catch(e) {
        console.warn('reuse-subscribe check failed', e);
    }

    _connectPromise = (async () => {
        try {
            await rawConnect(agentId, false, projectId, threadId);
            const sock = window.__lastSocket;
            const subscribePayload = { type: 'subscribe', project_id: projectId || null, thread_id: threadId || null };
            if (sock && sock.readyState === WebSocket.OPEN) sock.send(JSON.stringify(subscribePayload));
            else setTimeout(() => sock?.send?.(JSON.stringify(subscribePayload)), 120);

            _connected = true;
            notifyStatusChange(true);
            return;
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
