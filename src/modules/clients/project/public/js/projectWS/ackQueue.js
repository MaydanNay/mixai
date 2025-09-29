// /src/.../stream/ackQueue.js
/**
 * Отвечает за исходящую очередь (pendingQueue), queuedAckPlaceholders и ackCallbacks.
 * Этот модуль экспортирует:
 *   - init({ sendRaw, safeNotify })
 *   - makeIdempotencyKey()
 *   - sendMessage(...)  // возвращает Promise(ack)
 *   - onSocketOpen(socket) // вызывает drain pendingQueue -> отправляет via sendRaw and sets ackCallbacks
 *   - handleAckPayload(payload, connId) // вызывается из wsCore.onmessage для обработки sent_message ACK
 *
 * Логика: queuedAckPlaceholders держит резолвы для сообщений, которые ещё не были отправлены (поставлены в pendingQueue).
 * ackCallbacks — резолвы для сообщений которые уже отправлены и ожидают ACK (timeoutId).
 */

import { MAX_PENDING } from './constants.js';

let sendRawFn = null;
let safeNotify = (m) => { try { if (typeof window.showNotification === 'function') window.showNotification(m); else console.info(m);} catch(_){} };

const pendingQueue = [];
const queuedAckPlaceholders = new Map(); // idempotency -> { resolve, reject, timeoutId, timeoutMs, queued }
const ackCallbacks = new Map(); // idempotency -> { resolve, reject, timeoutId, connId }

export function init({ sendRaw, notify }) {
  sendRawFn = sendRaw;
  if (typeof notify === 'function') safeNotify = notify;
}

export function makeIdempotencyKey() {
  return 'c_' + Date.now() + '_' + Math.random().toString(36).slice(2,9);
}

/**
 * sendMessage(text, attachments, agentId, customerId, projectId, threadId, timeoutMs, externalIdempotencyKey)
 * возвращает Promise, который разрешится при получении sent_message ACK от серверa, либо отклонится при таймауте/закрытии.
 */
export async function sendMessage(payloadWrapper /* see usage in wsCore */) {
  // payloadWrapper: { payload, idempotencyKey, snapshotMeta }
  const { payload, idempotencyKey, snapshot } = payloadWrapper;
  const key = idempotencyKey;
  // создаём промис
  let ackResolve, ackReject;
  const ackPromise = new Promise((res, rej) => { ackResolve = res; ackReject = rej; });
  // поместим placeholder
  queuedAckPlaceholders.set(key, { resolve: ackResolve, reject: ackReject, timeoutId: null, timeoutMs: payload.__timeoutMs || 25000, queued: false });

  // если sendRaw доступен и сокет открыт мы можем отправить сейчас
  const sentImmediate = sendRawFn && sendRawFn(payload);

  if (!sentImmediate) {
    if (pendingQueue.length >= MAX_PENDING) pendingQueue.shift();
    pendingQueue.push(Object.assign({}, payload, snapshot || {}));
    safeNotify("Сообщение поставлено в очередь - ожидается соединение");
  } else {
    // отправлено: переносим из queued -> ackCallbacks с таймаутом
    const cb = queuedAckPlaceholders.get(key);
    const connId = (typeof window !== 'undefined' && window.__lastSocket && window.__lastSocket.__connectId) ? window.__lastSocket.__connectId : null;
    if (!cb) {
      // fallback: поставим таймаут прямо в ackCallbacks
      const to = setTimeout(() => {
        const existing = ackCallbacks.get(key);
        if (existing && existing.connId === connId) {
          ackCallbacks.delete(key);
          try { existing.reject(new Error('ack_timeout')); } catch(e) {}
        }
      }, payload.__timeoutMs || 25000);
      ackCallbacks.set(key, { resolve: ackResolve, reject: ackReject, timeoutId: to, connId });
    } else {
      const to = setTimeout(() => {
        const cb2 = ackCallbacks.get(key);
        if (cb2 && cb2.connId === connId) {
          ackCallbacks.delete(key);
          try { cb2.reject(new Error('ack_timeout')); } catch(e) {}
        }
      }, cb.timeoutMs || 25000);
      ackCallbacks.set(key, { resolve: cb.resolve, reject: cb.reject, timeoutId: to, connId });
      queuedAckPlaceholders.delete(key);
    }
  }

  return ackPromise;
}

// Drain pendingQueue when socket opens: this will call sendRaw and setup ackCallbacks
export function onSocketOpen(socket) {
    // move through pendingQueue and send
    while (pendingQueue.length) {
        const item = pendingQueue.shift();
        if (!item) continue;
        
        // restore snapshot fields if used (some callers attach __snapshot_project_id)
        // assume item already prepared for sendRaw
        // extract idempotency key
        const key = item.message?.idempotency_key || item.idempotency_key || (item.message && item.message.idempotency_key);
        if (key && queuedAckPlaceholders.has(key)) {
            const ph = queuedAckPlaceholders.get(key);
            if (ph) {
                queuedAckPlaceholders.delete(key);
                const connId = socket && socket.__connectId ? socket.__connectId : null;
                const timeoutMsLocal = (ph && ph.timeoutMs) ? ph.timeoutMs : 25000;
                const to = setTimeout(() => {
                    const existing = ackCallbacks.get(key);
                    if (existing && existing.connId === connId) {
                        ackCallbacks.delete(key);
                        try { existing.reject(new Error('ack_timeout')); } catch (e) {}
                    }
                }, timeoutMsLocal);
                ackCallbacks.set(key, { resolve: ph.resolve, reject: ph.reject, timeoutId: to, connId });
            }
        }
        try {
            const clean = Object.assign({}, item);
            delete clean.__snapshot_project_id;
            delete clean.__snapshot_thread_id;
            sendRawFn && sendRawFn(clean);
        } catch(e) { 
            console.warn('drain failed', e); 
        }
    }
}

// handle ack payloads (from wsCore.onmessage)
// returns true if handled here (so wsCore can skip further processing)
export function handleAckPayload(payload, connId) {
    const ackKey = payload.idempotency_key || payload.message?.idempotency_key;
    if (!ackKey) return false;
    if (payload.type !== 'sent_message') return false;

    const key = ackKey;
    // Resolve ackCallbacks if exist
    const cb = ackCallbacks.get(key);
    if (cb) {
        try { clearTimeout(cb.timeoutId); cb.resolve(payload); } catch(e) {}
        ackCallbacks.delete(key);
    } else {
        // Might be that placeholder still in queuedAckPlaceholders (not sent) - ignore here
    }
    return true;
}

// Called on socket close to reject ackCallbacks which were for this conn
export function rejectCallbacksForConn(connId) {
    for (const [k, cb] of Array.from(ackCallbacks.entries())) {
        if (cb && cb.connId === connId) {
            try { clearTimeout(cb.timeoutId); cb.reject(new Error('socket_closed')); } catch(e) {}
            ackCallbacks.delete(k);
        }
    }
    for (const [k, ph] of Array.from(queuedAckPlaceholders.entries())) {
        try { ph.reject(new Error('socket_closed')); } catch(e) {}
        queuedAckPlaceholders.delete(k);
    }
}
