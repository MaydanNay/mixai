import { appendMessage } from '/chat/js/messageRenderer.js';

export let socket;
let pendingQueue = [];
let reconnectAttempts = 0;
let heartbeatTimer = null;
let heartbeatTimeout = null;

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

// sendMessage: используется UI-код -> отправляет или ставит в очередь
export async function sendMessage(text, attachments = []) {
    if (!text && (!attachments || attachments.length === 0)) return false;
    const payload = { message: { text_response: text, attachments }, type: 'user_message' };

    if (!sendRaw(payload)) {
        pendingQueue.push(payload);
        if (typeof showNotification === 'function') showNotification("Сообщение поставлено в очередь - ожидается соединение");
        return false;
    }
    return true;
}

function startHeartbeat() {
    clearInterval(heartbeatTimer);
    clearTimeout(heartbeatTimeout);
    heartbeatTimer = setInterval(() => {
        try {
            sendRaw({ type: 'ping' });
            heartbeatTimeout = setTimeout(() => {
                if (socket) socket.close();
            }, 10000);
        } catch(e) {}
    }, 25000);
}

function connectWebSocket() {
    const protocol = location.protocol === 'https:' ? 'wss://' : 'ws://';
    const params = new URLSearchParams(location.search);
    const agentId = params.get('agent_id');
    const testMode = params.get('test') === '1' || params.get('test') === 'true';
    const wsPath = '/ws/agent';
    const qp = [];
    if (agentId) qp.push(`agent_id=${encodeURIComponent(agentId)}`);
    if (testMode) qp.push('test=1');
    if (qp.length) wsPath += '?' + qp.join('&');

    socket = new WebSocket(protocol + location.host + wsPath);

    socket.onopen = () => {
        console.log("WebSocket открыт");
        reconnectAttempts = 0;
        while (pendingQueue.length) sendRaw(pendingQueue.shift());
        startHeartbeat();
    };

    socket.onmessage = (event) => {
        let payload;
        try { 
            payload = JSON.parse(event.data); 
        } catch(e) { 
            console.error("WS parse error", e); return; 
        }
        
        if (payload.type === 'pong') {
            clearTimeout(heartbeatTimeout);
            return;
        }

        // Сообщение от сервера ожидаем в форме:
        if (payload.error) {
            appendMessage({ text_response: payload.error }, 'error', Date.now());
            return;
        }

        const msg = payload.message || payload;
        const role = payload.role || (payload.type === 'ai_response' ? 'assistant' : (payload.type === 'user_message' ? 'user' : 'assistant'));
        const createdAt = payload.created_at || Date.now();
        appendMessage(msg, role, createdAt);
    };

    socket.onclose = () => {
        console.log("WS закрыт, переподключение...");
        clearInterval(heartbeatTimer);
        clearTimeout(heartbeatTimeout);
        const timeout = Math.min(30000, 1000 * (2 ** reconnectAttempts));
        reconnectAttempts++;
        setTimeout(connectWebSocket, timeout);
    };

    socket.onerror = (err) => {
        console.error("WebSocket ошибка:", err);
        if (socket) socket.close();
    };
}

// автоматически стартуем при загрузке страницы
window.addEventListener("load", () => {
    try { connectWebSocket(); } catch(e) { console.error(e); }
});

export { connectWebSocket };