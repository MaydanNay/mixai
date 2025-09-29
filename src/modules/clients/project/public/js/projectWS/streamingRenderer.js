// src/modules/clients/project/public/js/projectWS/streamingRenderer.js

import { STREAM_INACTIVITY_TIMEOUT } from './constants.js';
import { appendMessage, renderToolBlockUnderMessage } from '/chat/js/messageRenderer.js';

/**
 * Отвечает за streaming ответ ассистента (частичные дельты).
 * Экспортирует:
 *   - createOrUpdateStreamMessage(payload)
 *   - clearStreamingBuffers()  // очистка / при закрытии
*/

const streamingBuffers = new Map();

export function createOrUpdateStreamMessage(payload) {
    const delta = (payload.delta || payload.message?.delta || '') || '';
    const explicitPartial = payload.partial === true;
    const explicitFinal = payload.complete === true;
    const isFinal = explicitFinal;
    const isPartial = explicitPartial || (delta && !explicitFinal);

    const key = payload.idempotency_key || payload.message_id 
        || (payload.thread_id ? `thread:${payload.thread_id}` : `project:${payload.project_id}`) 
        || Math.random().toString(36).slice(2);
    let buf = streamingBuffers.get(key);

    if (!buf) {
        const msg = {
            text_response: '',
            tools: payload.tools || [],
            project_id: payload.project_id || payload.message?.project_id || null,
            thread_id: payload.thread_id || payload.message?.thread_id || null,
            idempotency_key: payload.idempotency_key || null,
            __streaming: true,
        };
        const createdAt = payload.created_at || Date.now();
        const el = appendMessage(msg, 'assistant', createdAt);
        buf = { text: '', el, lastUpdate: Date.now(), timeoutId: null };
        streamingBuffers.set(key, buf);
    }

    try {
        buf.text += delta;
        buf.lastUpdate = Date.now();

        if (buf.el) {
            try {
                const content = buf.el.querySelector('.message-text') || buf.el.querySelector('.message-content') || buf.el;
                if (content) {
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

        if (isFinal) {
            try {
                if (buf.el) {
                    buf.el.classList.remove('pending','local');
                    buf.el.setAttribute('data-server-id', payload.message_id || '');
                    const timeSpan = buf.el.querySelector('.message-time');
                    if (timeSpan) timeSpan.textContent = new Date(payload.created_at || Date.now()).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'});
                }
                if (Array.isArray(payload.tools) && payload.tools.length) {
                    try { 
                        renderToolBlockUnderMessage(buf.el, payload.tools, payload.project_id || 'global', { autoPin: true, temp: false }); 
                    } catch(e) { 
                        console.warn('render tools after stream final failed', e); 
                    }
                }
            } catch(e) { 
                console.warn('stream finalize failed', e); 
            }
            if (buf.timeoutId) clearTimeout(buf.timeoutId);
            streamingBuffers.delete(key);
        } else {
            if (buf.timeoutId) clearTimeout(buf.timeoutId);
            buf.timeoutId = setTimeout(() => { try { streamingBuffers.delete(key); } catch(e) {} }, STREAM_INACTIVITY_TIMEOUT);
        }
    } catch(e) {
        console.warn('createOrUpdateStreamMessage failed', e);
    }
}

export function clearStreamingBuffers() {
    for (const [k, buf] of streamingBuffers.entries()) {
        try {
            if (buf.timeoutId) clearTimeout(buf.timeoutId);
            if (buf.el) { 
                buf.el.classList.remove('pending'); 
                buf.el.classList.add('failed'); 
            }
        } catch (_) {}
    }
    streamingBuffers.clear();
}
