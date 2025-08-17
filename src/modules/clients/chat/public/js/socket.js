import { currentChatId, navigateToChat } from '/chat/js/chatDialog.js';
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
        console.log("Необработанное сообщение:", event.data);
        try {
            let msg;
            try {
                msg = JSON.parse(event.data);
            } catch (e) {
                console.warn("Не удалось распарсить WS payload:", e, event.data);
                return;
            }

            if (!msg || !msg.type) return;

            if (msg.type === "new_message" || msg.type === "sent_message" || msg.type === "ai_response") {
                const customerId = String(msg.customer_id);
                let activeChatId = null;
                try {
                    if (typeof window.getCurrentChatId === 'function') {
                        activeChatId = String(window.getCurrentChatId());
                    } else {
                        activeChatId = String(currentChatId);
                    }
                } catch (e) {
                    activeChatId = String(currentChatId || '');
                }

                // найдем существующий item
                let chatItem = document.querySelector(`.chat-item[data-customer-id="${customerId}"]`);
                const list = document.getElementById("main-chat-list");

                const lastMessage = (msg.message && (msg.message.text_response || (msg.message.attachments ? 'Вложение' : ''))) || '';
                const lastTime = (msg.message && msg.message.created_at)  
                    ? new Date(msg.message.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) 
                    : new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

                if (chatItem) {
                    const lastMessageEl = chatItem.querySelector('.chat-message');
                    const timeEl = chatItem.querySelector('.chat-time');
                    if (lastMessageEl) lastMessageEl.textContent = lastMessage;
                    if (timeEl) timeEl.textContent = lastTime;
                    const nameEl = chatItem.querySelector('.chat-name');
                    if (msg.customer_name && nameEl.textContent !== msg.customer_name) {
                        nameEl.textContent = msg.customer_name;
                    }
                    const avatarEl = chatItem.querySelector('.chat-avatar');
                    if (msg.customer_avatar && avatarEl && avatarEl.src !== msg.customer_avatar) {
                        avatarEl.src = msg.customer_avatar;
                    }
                    list.prepend(chatItem);

                    // // Управление статусом "непрочитано"
                    // if (msg.type === "new_message" && customerId !== String(currentChatId)) {
                    //     chatItem.classList.add("unread");
                    // } else {
                    //     chatItem.classList.remove("unread");
                    // }
                    
                    // // Если пришло новое сообщение - всегда отмечаем как непрочитанное
                    // if (msg.type === "new_message") {
                    //     chatItem.classList.add("unread");
                    // }
                    // // Если бизнес что‑то отправил - снимаем метку
                    // if (msg.type === "sent_message") {
                    //     chatItem.classList.remove("unread");
                    // }
                } else if (msg.type === "new_message") {
                    addChatListItem({
                        customer_id: customerId,
                        customer_name: msg.customer_name || 'Неизвестный клиент',
                        customer_avatar: msg.customer_avatar || '/chat/images/defaultavatar.png',
                        last_message: lastMessage,
                        last_time: msg.message.created_at || new Date().toISOString(),
                        service: msg.service || 'unknown',
                        unread: true
                    });
                    chatItem = document.querySelector(`.chat-item[data-customer-id="${customerId}"]`);
                } else {
                    console.warn(`Чат для ${customerId} не найден и не является новым сообщением`);
                }

                // пометим непрочитано / прочитано - только если элемент найден
                if (chatItem) {
                    if (msg.type === "new_message") {
                        chatItem.classList.add("unread");
                    }
                    if (msg.type === "sent_message") {
                        chatItem.classList.remove("unread");
                    }
                }

                // Добавляем сообщение в текущий чат
                if (customerId === String(currentChatId)) {
                    const role = (msg.type === "sent_message") ? "business" 
                        : (msg.type === "ai_response") ? "assistant" 
                        : (msg.message && msg.message.role) || "customer";
                    appendMessage(msg.message, role, msg.message && msg.message.created_at);
                } else if (msg.type === "new_message") {
                    if (customerId !== String(currentChatId)) {
                        chatItem.classList.add("unread");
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
