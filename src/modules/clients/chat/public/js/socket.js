import { navigateToChat } from '/chat/js/chatDialog.js';
import { appendMessage } from '/chat/js/messageRenderer.js';
import { fetchChats } from '/chat/js/chatList.js';
import { iconMap } from '/chat/js/iconMap.js';

export let socket = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/business');

let reconnectAttempts = 0;
const maxAttempts = 5;
socket.onclose = () => {
    if (reconnectAttempts < maxAttempts) {
        console.log("WebSocket закрыт, переподключаемся...");
        setTimeout(() => {
            socket = new WebSocket(socket.url)
            attachSocketHandlers();
        }, 1000);
    } else {
        console.error("Превышено количество попыток переподключения");
        showNotification("Потеряно соединение с сервером");
    }
};
socket.onerror = err => {
    console.error("Ошибка WebSocket:", err);  
    socket.close();
}

function addChatListItem({ customer_id, customer_name, customer_avatar, last_message, last_time, service, unread }) {
    const list = document.getElementById("main-chat-list");
    const item = document.createElement("div");
    item.className = "chat-item";
    item.dataset.customerId = customer_id;
    
    const socialIconSrc = iconMap[service] || '';
    const avatarWrapper = document.createElement("div");
    avatarWrapper.className = "avatar-wrapper-chat";
    avatarWrapper.innerHTML = `
        <img src="${customer_avatar}" class="chat-avatar">
        <img class="social-icon" src="${socialIconSrc}" alt="Social Icon" style="display: ${socialIconSrc ? 'block' : 'none'}">
    `;

    // Создаём chat-details
    const chatDetails = document.createElement("div");
    chatDetails.className = "chat-details";
    chatDetails.innerHTML = `
        <p class="chat-name">${customer_name}</p>
        <p class="chat-message" id="chat-last-message">${last_message}</p>
    `;

    // Создаём chat-time как div
    const timeDiv = document.createElement("div");
    timeDiv.className = "chat-time";
    timeDiv.textContent = new Date(last_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    // Добавляем все части в item
    item.appendChild(avatarWrapper);
    item.appendChild(chatDetails);
    item.appendChild(timeDiv);
    item.onclick = () => navigateToChat(customer_id, customer_name, customer_avatar, service);
    
    if (unread) item.classList.add("unread");

    list.prepend(item);
}

function attachSocketHandlers() {
    socket.onopen = () => {
        console.log("WebSocket для бизнеса открыт")
        fetchChats();
    };
    socket.onmessage = (event) => {
        try {
            let msg;
            try {
                msg = JSON.parse(event.data);
            } catch (e) {
                console.warn("Не удалось распарсить WS payload:", e, event.data);
                return;
            }
            if (!msg || !msg.type) return;

            if (msg.type === "mark_read") {
                try {
                    const cid = String(msg.customer_id || msg.contact_id || '');
                    if (cid) {
                        const item = document.querySelector(`.chat-item[data-customer-id="${cid}"]`);
                        if (item) item.classList.remove('unread');
                    }
                    const chatDialogEl = document.getElementById('chat-dialog');
                    if (chatDialogEl && String(chatDialogEl.dataset.currentCustomerId) === String(cid)) {
                        const chatItem = document.querySelector(`.chat-item[data-customer-id="${cid}"]`);
                        if (chatItem) chatItem.classList.remove('unread');
                    }
                } catch (e) {
                    console.warn('[socket] mark_read handling failed', e);
                }
                return;
            }

            if (msg.type === "new_message" || msg.type === "sent_message" || msg.type === "ai_response") {
                const customerId = String(msg.customer_id || '');

                // Безопасно читаем открытый чат
                let activeChatId = '';
                try {
                    const chatDialogEl = document.getElementById('chat-dialog');
                    if (chatDialogEl && chatDialogEl.dataset.currentCustomerId) {
                        activeChatId = String(chatDialogEl.dataset.currentCustomerId);
                    } else if (typeof window !== 'undefined' && typeof window.getCurrentChatId === 'function') {
                        activeChatId = String(window.getCurrentChatId() || '');
                    } else {
                        activeChatId = '';
                    }
                } catch (e) {
                    console.warn("[socket] reading current chat id failed:", e);
                    activeChatId = '';
                }

                // helper: извлекает полезный текст из разных форматов
                function extractText(val) {
                    if (val === null || typeof val === 'undefined') return '';
                    if (typeof val === 'string') return val.trim();
                    if (Array.isArray(val)) {
                        for (const it of val) {
                            if (!it) continue;
                            if (typeof it === 'string' && it.trim()) return it.trim();
                            if (typeof it === 'object') {
                                if (it.text_response && String(it.text_response).trim()) return String(it.text_response).trim();
                                if (it.content && String(it.content).trim()) return String(it.content).trim();
                                if (it.message && String(it.message).trim()) return String(it.message).trim();
                            }
                        }
                        return '';
                    }
                    if (typeof val === 'object') {
                        return String(val.text_response || val.content || val.message || '').trim();
                    }
                    return String(val).trim();
                }

                // Нормализуем message - сделаем удобный объект для appendMessage
                const rawMsg = msg.message || {};
                const textFromRaw = extractText(rawMsg.text_response || rawMsg.customer_message || rawMsg.content);
                const attachmentsFromRaw = Array.isArray(rawMsg.attachments) ? rawMsg.attachments : (rawMsg.attachments ? [rawMsg.attachments] : []);

                const normalizedMessage = {
                    text_response: textFromRaw || '',
                    attachments: attachmentsFromRaw,
                    created_at: rawMsg.created_at || msg.created_at || new Date().toISOString()
                };

                // Обновляем список чатов (last message / time). Сначала ищем элемент списка
                let chatItem = document.querySelector(`.chat-item[data-customer-id="${customerId}"]`);
                const list = document.getElementById("main-chat-list");
                
                let lastMessageLabel = normalizedMessage.text_response || (Array.isArray(normalizedMessage.attachments) && normalizedMessage.attachments.length ? 'Вложение' : '');
                if (!lastMessageLabel) {
                    if (msg.type === "ai_response" || msg.type === "assistant") lastMessageLabel = "Агент: сообщение";
                    else if (msg.type === "sent_message" || msg.type === "business") lastMessageLabel = "Вы: сообщение";
                    else lastMessageLabel = "Нет текста";
                }

                const lastTimeLabel = normalizedMessage.created_at
                    ? new Date(normalizedMessage.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
                    : new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

                if (!chatItem) {
                    addChatListItem({
                        customer_id: customerId,
                        customer_name: msg.customer_name || 'Неизвестный клиент',
                        customer_avatar: msg.customer_avatar || '/chat/images/defaultavatar.png',
                        last_message: lastMessageLabel,
                        last_time: normalizedMessage.created_at,
                        service: msg.service || 'unknown',
                        unread: (msg.type === "new_message")
                    });
                    chatItem = document.querySelector(`.chat-item[data-customer-id="${customerId}"]`);
                }
                
                if (chatItem) {
                    const lastMessageEl = chatItem.querySelector('.chat-message');
                    const timeEl = chatItem.querySelector('.chat-time');
                    if (lastMessageEl) lastMessageEl.textContent = lastMessageLabel;
                    if (timeEl) timeEl.textContent = lastTimeLabel;

                    const nameEl = chatItem.querySelector('.chat-name');
                    if (msg.customer_name && nameEl && nameEl.textContent !== msg.customer_name) {
                        nameEl.textContent = msg.customer_name;
                    }
                    const avatarEl = chatItem.querySelector('.chat-avatar');
                    if (msg.customer_avatar && avatarEl && avatarEl.src !== msg.customer_avatar) {
                        avatarEl.src = msg.customer_avatar;
                    }
                    if (list && chatItem.parentNode === list) list.prepend(chatItem);

                    // Управление статусом "непрочитано"
                    if (msg.type === "new_message") {
                        if (customerId !== String(activeChatId)) {
                            chatItem.classList.add("unread");
                        } else {
                            chatItem.classList.remove("unread");
                        }
                    } else if (msg.type === "sent_message" || msg.type === "ai_response") {
                        chatItem.classList.remove("unread");
                        try { 
                            fetchChats(); 
                        } catch (e) { 
                            console.warn("fetchChats failed", e); 
                        }
                    }
                }

                // Добавляем сообщение в текущий чат
                if (customerId && activeChatId && customerId === String(activeChatId)) {
                    try {
                        let role;
                        if (msg.type === "sent_message") {
                            role = "business";
                        } else if (msg.type === "ai_response") {
                            role = "assistant";
                            normalizedMessage.role = "assistant";
                        } else {
                            role = rawMsg.role || "customer";
                        }
                        appendMessage(normalizedMessage, role, normalizedMessage.created_at);

                        // Пользователь видит сообщение - помечаем как прочитанное визуально
                        if (chatItem) chatItem.classList.remove("unread");
                        
                        // Синхронизируем список чатов
                        fetchChats(); 
                    } catch (err) {
                        console.error("[socket] appendMessage failed:", err, { normalizedMessage, msg });
                    }
                } else if (msg.type === "new_message") {
                    if (customerId !== String(activeChatId)) {
                        if (chatItem) chatItem.classList.add("unread");
                        showNotification(`Поступило новое сообщение от ${msg.customer_name || 'Неизвестного клиента'}`);
                    }
                }
            }
        } catch (e) {
            console.error("Ошибка обработки сообщения WebSocket:", e);
        }
    };
};
attachSocketHandlers();

window.addEventListener("beforeunload", () => {
    if (socket) socket.close();
});
