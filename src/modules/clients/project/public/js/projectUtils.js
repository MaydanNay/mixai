// /project/js/projectUtils.js

import { D } from '/project/js/projectDOM.js';
import { isNearBottom } from '/chat/js/messageRenderer.js';
import { closeWebSocket as streamCloseSocket } from '/project/js/projectWS.js';

let _userInteractionTimer = null;

export function markUserInteracting() {
    const chatMessages = D.chatMessages();
    if (!chatMessages) return;
    chatMessages._userInteracting = true;
    clearTimeout(_userInteractionTimer);
    _userInteractionTimer = setTimeout(() => { chatMessages._userInteracting = false; }, 700);
}


export function attachInteractionListeners() {
    const chatMessages = D.chatMessages();
    if (!chatMessages) return;
    ['wheel','touchstart','pointerdown','scroll'].forEach(ev =>
        chatMessages.addEventListener(ev, markUserInteracting, { passive: true })
    );
}


export function scrollChatToBottom(instant = true) {
    const chatMessages = D.chatMessages();
    if (!chatMessages) return;
    if (chatMessages._userInteracting) return;
    if (chatMessages._scrollTimer) clearTimeout(chatMessages._scrollTimer);
    chatMessages._scrollTimer = setTimeout(() => {
        const should = isNearBottom(chatMessages);
        if (!should) return;

        if (instant) {
            chatMessages.scrollTop = chatMessages.scrollHeight;
            setTimeout(() => { chatMessages.scrollTop = chatMessages.scrollHeight; }, 30);
            return;
        }

        const start = chatMessages.scrollTop;
        const end = chatMessages.scrollHeight;
        const duration = 220;
        const startTs = performance.now();
        function tick(now) {
            const t = Math.min(1, (now - startTs)/duration);
            const ease = (1 - Math.cos(Math.PI * t)) / 2;
            chatMessages.scrollTop = start + (end - start) * ease;
            if (t < 1) requestAnimationFrame(tick);
        }
        requestAnimationFrame(tick);
    }, 40);
}


export async function safeCloseSocket() {
    try {
        if (typeof streamCloseSocket === 'function') {
            try {
                await streamCloseSocket();
            } catch (e) {
                if (e && (e.message === 'socket_closed_by_user' || e.code === 'socket_closed_by_user')) {
                    console.info('safeCloseSocket: socket already closed by user (ignored).');
                } else {
                    throw e;
                }
            }
            return;
        }
    } catch (e) {
        console.warn('safeCloseSocket -> streamCloseSocket failed', e);
    }

    try {
        const s = window.__lastSocket;
        if (s && (s.readyState === WebSocket.OPEN || s.readyState === WebSocket.CONNECTING)) {
            try {
                s.close();
                await new Promise(res => setTimeout(res, 200));
            } catch (e) {
                console.warn('safeCloseSocket fallback close failed', e);
            }
        }
    } catch (e) {
        console.warn('safeCloseSocket fallback error', e);
    } finally {
        try { window.__lastSocket = null; } catch (e){}
    }
}

export function getSidebarComputedWidth() {
    try {
        const v = getComputedStyle(document.documentElement).getPropertyValue('--sidebar-w') || '';
        const n = parseInt(v, 10);
        return (Number.isFinite(n) && n > 0) ? n : 260;
    } catch (e) {
        return 260;
    }
}