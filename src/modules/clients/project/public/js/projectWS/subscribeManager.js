// src/modules/clients/project/public/js/projectWS/subscribeManager.js

import { makeIdempotencyKey } from './ackQueue.js';
import { SUBSCRIBE_TIMEOUT_MS } from './constants.js';

/**
 * pendingSubscribes Map хранит ожидания для req_id от subscribe.
 * API:
 *   - sendSubscribeAndWait(socket, project_id, thread_id, timeoutMs)
 *   - rejectAllForConn(connId)  // при закрытии соединения
*/

const pendingSubscribes = new Map();

export function rejectAllPendingSubscribesForConn(connId) {
    for (const [rid, entry] of Array.from(pendingSubscribes.entries())) {
        try {
            if (!entry || !entry.connId || entry.connId !== connId) continue;
            clearTimeout(entry.timeoutId);
            entry.reject(new Error('socket_closed'));
            pendingSubscribes.delete(rid);
        } catch (e) {}
    }
}

export function sendSubscribeAndWait(sock, project_id, thread_id, timeoutMs = SUBSCRIBE_TIMEOUT_MS) {
    let reqId = null;
    let timeoutId = null;
    return new Promise((resolve, reject) => {
        try {
            if (!sock || sock.readyState !== WebSocket.OPEN) return reject(new Error('socket_not_open'));
            do { reqId = makeIdempotencyKey(); } while (pendingSubscribes.has(reqId));
            const payload = { type: 'subscribe', req_id: reqId, project_id: project_id || null, thread_id: thread_id || null };
            const connId = sock.__connectId || null;

            timeoutId = setTimeout(() => {
                const entry = pendingSubscribes.get(reqId);
                if (entry) pendingSubscribes.delete(reqId);
                reject(new Error('subscribe_timeout'));
            }, timeoutMs);

            pendingSubscribes.set(reqId, { resolve, reject, timeoutId, connId });

            sock.send(JSON.stringify(payload));
        } catch (e) {
            if (timeoutId) clearTimeout(timeoutId);
            if (reqId) pendingSubscribes.delete(reqId);
            return reject(e);
        }
    });
}

export function handleSubscribeAck(payload, connId, onSubscribedCb) {
    const reqId = payload.req_id;
    if (!reqId || !pendingSubscribes.has(reqId)) return false;

    const waiter = pendingSubscribes.get(reqId);

    // stale ack check
    if (waiter.connId && waiter.connId !== connId) {
        clearTimeout(waiter.timeoutId);
        pendingSubscribes.delete(reqId);
        return true; // handled (ignored as stale)
    }

    clearTimeout(waiter.timeoutId);
    pendingSubscribes.delete(reqId);

    if (payload.type === 'subscribed' && payload.ok) {
        try {
            if (typeof onSubscribedCb === 'function') onSubscribedCb(payload);
            waiter.resolve(payload);
        } catch(e) { 
            try { waiter.reject(e); } catch(_) {} 
        }
    } else {
        try { waiter.reject(new Error(payload.error || 'subscribe_rejected')); } catch(e) {}
    }
    return true;
}
