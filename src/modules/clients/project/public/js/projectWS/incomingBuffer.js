// src/modules/clients/project/public/js/projectWS/incomingBuffer.js

import { MAX_INCOMING_PER_KEY, MAX_INCOMING_KEYS } from './constants.js';
import { pushToUIBatch } from './uiBatcher.js';

/**
 * Буфер входящих сообщений для других thread/project.
 * Экспорт:
 *   - pushIncomingBuffer(key, payload)
 *   - deliverBufferedMessagesFor(threadOrProjectId)
*/

const incomingBuffer = new Map();
const incomingIndex = new Map();

function bufferKeyFor({thread, project}) {
    if (thread) return `thread:${thread}`;
    if (project) return `project:${project}`;
    return null;
}

export function pushIncomingBuffer(key, payload) {
    if (!key) return;
    const arr = incomingBuffer.get(key) || [];
    if (arr.length >= MAX_INCOMING_PER_KEY) arr.shift();
    arr.push({ ts: Date.now(), payload });
    incomingBuffer.set(key, arr);
    incomingIndex.set(key, Date.now());
    if (incomingIndex.size > MAX_INCOMING_KEYS) {
        const entries = Array.from(incomingIndex.entries()).sort((a,b) => a[1] - b[1]);
        const removeCount = incomingIndex.size - MAX_INCOMING_KEYS;
        for (let i=0; i<removeCount; i++) {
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
                const ROLE_MAP = { ai:'assistant', assistant:'assistant', bot:'assistant', user:'user', customer:'user', client:'user', system:'system' };
                let role = (p.role && ROLE_MAP[p.role]) || (p.type === 'ai_response' ? 'assistant' : (p.type === 'user_message' ? 'user' : 'assistant'));
                const createdAt = p.created_at || Date.now();
                pushToUIBatch(msg, role, createdAt);
            } catch(e) { 
                console.warn('deliverBufferedMessagesFor error', e); 
            }
        }
    }
}
