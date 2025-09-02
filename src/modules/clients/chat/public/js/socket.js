import { navigateToChat } from '/chat/js/chatDialog.js';
import { appendMessage } from '/chat/js/messageRenderer.js';
import { fetchChats } from '/chat/js/chatList.js';
import { iconMap } from '/chat/js/iconMap.js';

export let socket = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/business');
export let pendingOutgoing = new Set();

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
    const img = document.createElement('img');
    img.className = 'chat-avatar';
    img.src = customer_avatar || '/chat/images/defaultavatar.png';
    avatarWrapper.appendChild(img);
    const icon = document.createElement('img');
    icon.className = 'social-icon';
    icon.src = socialIconSrc;
    icon.alt = 'Social Icon';
    icon.style.display = socialIconSrc ? 'block' : 'none';
    avatarWrapper.appendChild(icon);

    // Создаём chat-details
    const chatDetails = document.createElement("div");
    chatDetails.className = "chat-details";
    const nameP = document.createElement('p');
    nameP.className = 'chat-name';
    nameP.textContent = customer_name || 'Неизвестный клиент';

    const msgP = document.createElement('p');
    msgP.className = 'chat-message';
    msgP.textContent = last_message || '';
    chatDetails.appendChild(nameP);
    chatDetails.appendChild(msgP);

    // Создаём chat-time внутри chat-right
    const right = document.createElement('div');
    right.className = 'chat-right';
    const timeEl = document.createElement("div");
    timeEl.className = "chat-time";
    timeEl.textContent = last_time ? new Date(last_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '';
    right.appendChild(timeEl);

    // unread может быть boolean или число
    let unreadCount = 0;
    if (typeof unread === 'number') unreadCount = unread;
    else if (unread) unreadCount = 1;

    if (unreadCount > 0) {
        const badge = document.createElement('div');
        badge.className = 'unread-badge';
        badge.textContent = String(unreadCount);
        right.appendChild(badge);
        item.classList.add('unread');
    }

    // Добавляем все части в item
    item.appendChild(avatarWrapper);
    item.appendChild(chatDetails);
    item.appendChild(right);
    item.onclick = () => navigateToChat(customer_id, customer_name, customer_avatar, service);
    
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

            // --- ДО обработки типов ---
            const incomingKey = msg.idempotency_key 
                || msg.idempotencyKey 
                || (msg.message && (msg.message.idempotencyKey 
                || msg.message.clientMessageId));
            if (incomingKey && pendingOutgoing.has(incomingKey)) {
                pendingOutgoing.delete(incomingKey);
                return;
            }

            if (msg.type === "mark_read") {
                try {
                    const cid = String(msg.customer_id || msg.contact_id || '');
                    if (cid) {
                        const item = document.querySelector(`.chat-item[data-customer-id="${cid}"]`);
                        if (item) {
                            item.classList.remove('unread');
                            const b = item.querySelector('.unread-badge');
                            if (b) b.remove();
                        }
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

                    // // Управление статусом "непрочитано"
                    // if (msg.type === "new_message") {
                    //     if (customerId !== String(activeChatId)) {
                    //         chatItem.classList.add("unread");
                    //     } else {
                    //         chatItem.classList.remove("unread");
                    //     }
                    // } else if (msg.type === "sent_message" || msg.type === "ai_response") {
                    //     chatItem.classList.remove("unread");
                    //     try { 
                    //         fetchChats(); 
                    //     } catch (e) { 
                    //         console.warn("fetchChats failed", e); 
                    //     }
                    // }
                    // обновление бейджа (если сервер прислал число) или инкремент локально для new_message
                    try {
                        const badgeEl = chatItem.querySelector('.unread-badge');
                        if (typeof msg.unread_count === 'number') {
                            if (msg.unread_count > 0) {
                                if (badgeEl) badgeEl.textContent = String(msg.unread_count);
                                else {
                                    const newBadge = document.createElement('div');
                                    newBadge.className = 'unread-badge';
                                    newBadge.textContent = String(msg.unread_count);
                                    const rightBlock = chatItem.querySelector('.chat-right') || (() => { const r = document.createElement('div'); r.className='chat-right'; chatItem.appendChild(r); return r; })();
                                    rightBlock.appendChild(newBadge);
                                }
                                chatItem.classList.add('unread');
                            } else {
                                if (badgeEl) badgeEl.remove();
                                chatItem.classList.remove('unread');
                            }
                        } else {
                            // Если сервер не прислал count: при new_message инкрементируем
                            if (msg.type === "new_message") {
                                if (customerId !== String(activeChatId)) {
                                    if (badgeEl) {
                                        const val = Number(badgeEl.textContent || 0) + 1;
                                        badgeEl.textContent = String(val);
                                    } else {
                                        const newBadge = document.createElement('div');
                                        newBadge.className = 'unread-badge';
                                        newBadge.textContent = '1';
                                        const rightBlock = chatItem.querySelector('.chat-right') || (() => { const r = document.createElement('div'); r.className='chat-right'; chatItem.appendChild(r); return r; })();
                                        rightBlock.appendChild(newBadge);
                                    }
                                    chatItem.classList.add('unread');
                                } else {
                                    if (badgeEl) badgeEl.remove();
                                    chatItem.classList.remove('unread');
                                }
                            } else if (msg.type === "sent_message" || msg.type === "ai_response") {
                                if (badgeEl) badgeEl.remove();
                                chatItem.classList.remove('unread');
                            }
                        }
                    } catch (e) {
                        console.warn('[socket] update badge failed', e);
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
