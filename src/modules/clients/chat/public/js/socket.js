let socket;
document.addEventListener("DOMContentLoaded", () => {
    socket = new WebSocket(
        (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/business'
    );
    socket.onopen = () => console.log("WebSocket для бизнеса открыт");

    // socket.onmessage = (event) => {
    //     console.log("Необработанное сообщение:", event.data);
    //     let msg;
    //     try {
    //         msg = JSON.parse(event.data);
    //         if (msg.type === "new_message") {
    //             if (String(msg.customer_id) === String(currentChatId)) {
    //                 appendMessage(msg.message, msg.message.role, msg.message.created_at);
    //             } else {
    //                 showNotification(`Поступило новое сообщение от ${msg.customer_name}`);
    //                 const chatItem = document.querySelector(`.chat-item[data-customer-id="${msg.customer_id}"]`);
    //                 if (chatItem) {
    //                     chatItem.classList.add("new-message");
    //                 } else {
    //                     addChatListItem({
    //                         customer_id: msg.customer_id,
    //                         customer_name: msg.customer_name,
    //                         customer_avatar: '/chat/images/defaultavatar.png',
    //                         last_message: msg.message.text_response,
    //                         last_time: msg.message.created_at
    //                     });
    //                 }
    //             }
    //         } else if (msg.type === "sent_message" && String(msg.customer_id) === String(currentChatId)) {
    //             appendMessage(msg.message, "business", msg.message.created_at);
    //         } else if (msg.type === "ai_response" && String(msg.customer_id) === String(currentChatId)) {
    //             appendMessage(msg.message, "assistant");
    //         }
    //     } catch (e) {
    //         console.error("Некорректный формат сообщения WebSocket:", event.data);
    //     }
    // };

    socket.onmessage = (event) => {
        console.log("Необработанное сообщение:", event.data);
        let msg;
        try {
            msg = JSON.parse(event.data);

            if (msg.type === "new_message" || msg.type === "sent_message" || msg.type === "ai_response") {
                const customerId = String(msg.customer_id);
                console.log(`Обработка сообщения для customerId: ${customerId}`);

                setTimeout(() => {
                    const allChatIds = Array.from(document.querySelectorAll('.chat-item')).map(item => item.dataset.customerId);
                    console.log("Initial chat IDs after load:", allChatIds);
                }, 100);
                
                const allChatIds = Array.from(document.querySelectorAll('.chat-item')).map(item => item.getAttribute('data-customer-id'));
                console.log("Все customerId в DOM:", allChatIds);

                // Ищем существующий чат
                let chatItem = document.querySelector(`.chat-item[data-customer-id="${customerId}"]`);
                console.log("customerId в DOM:", chatItem);

                const list = document.getElementById("main-chat-list");
                const lastMessage = msg.message.text_response || (msg.message.attachments ? 'Вложение' : '');
                const lastTime = msg.message.created_at ? new Date(msg.message.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

                if (chatItem) {
                    // Обновляем существующий чат
                    console.log(`Обновляем чат для ${customerId}`);
                    const lastMessageEl = chatItem.querySelector('.chat-last-message');
                    const timeEl = chatItem.querySelector('.chat-time');
                    lastMessageEl.textContent = lastMessage;
                    timeEl.textContent = lastTime;

                    // Обновляем имя и аватар, если они есть в сообщении
                    const nameEl = chatItem.querySelector('.chat-name');
                    if (msg.customer_name && nameEl.textContent !== msg.customer_name) {
                        nameEl.textContent = msg.customer_name;
                    }
                    const avatarEl = chatItem.querySelector('.chat-avatar');
                    if (msg.customer_avatar && avatarEl.src !== msg.customer_avatar) {
                        avatarEl.src = msg.customer_avatar;
                    }

                    // Перемещаем в начало списка
                    list.prepend(chatItem);

                    // Управление статусом "непрочитано"
                    if (msg.type === "new_message" && customerId !== String(currentChatId)) {
                        chatItem.classList.add("unread");
                    } else {
                        chatItem.classList.remove("unread");
                    }
                } else if (msg.type === "new_message") {
                    // Добавляем новый чат только для новых сообщений
                    console.log(`Чат для ${customerId} не найден, добавляем новый`);
                    addChatListItem({
                        customer_id: customerId,
                        customer_name: msg.customer_name || 'Неизвестный клиент',
                        customer_avatar: msg.customer_avatar || '/chat/images/defaultavatar.png',
                        last_message: lastMessage,
                        last_time: msg.message.created_at,
                        service: msg.service || 'unknown',
                        unread: true
                    });
                } else {
                    console.warn(`Чат для ${customerId} не найден и не является новым сообщением`);
                }

                // Добавляем сообщение в текущий чат
                if (customerId === String(currentChatId)) {
                    const role = msg.type === "sent_message" ? "business" : (msg.type === "ai_response" ? "assistant" : msg.message.role);
                    appendMessage(msg.message, role, msg.message.created_at);
                }

                // Показываем уведомление для новых сообщений
                if (msg.type === "new_message" && customerId !== String(currentChatId)) {
                    showNotification(`Поступило новое сообщение от ${msg.customer_name || 'Неизвестного клиента'}`);
                }
            }
        } catch (e) {
            console.error("Ошибка обработки сообщения WebSocket:", e);
        }
    };

    socket.onclose = () => {
        console.log("WebSocket закрыт, переподключаемся...");
        setTimeout(() => {
            socket = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/business');
        }, 1000);
    };
    socket.onerror = (err) => {
        console.error("Ошибка WebSocket:", err);  
        socket.close();
    }
});

window.addEventListener("beforeunload", () => {
    if (socket) socket.close();
});
