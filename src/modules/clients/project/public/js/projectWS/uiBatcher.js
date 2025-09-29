// src/modules/clients/project/public/js/projectWS/uiBatcher.js

import { appendMessage, renderToolBlockUnderMessage, isEmptyAssistantMessage } from '/chat/js/messageRenderer.js';

/**
 * Маленький пакетный рендерер UI: собирает несколько входящих сообщений
 * и рендерит их в requestAnimationFrame.
 *
 * Экспорт: pushToUIBatch(msg, role, createdAt)
*/

let uiBatch = [];
let uiFlushPending = false;

export function pushToUIBatch(msg, role, createdAt) {
    if (role === 'assistant' && isEmptyAssistantMessage(msg)) return;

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
