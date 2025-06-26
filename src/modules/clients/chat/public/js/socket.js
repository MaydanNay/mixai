let socket;
document.addEventListener("DOMContentLoaded", () => {
    socket = new WebSocket(
        (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/business'
    );
    socket.onopen = () => console.log("WebSocket для бизнеса открыт");

    socket.onmessage = (event) => {
        console.log("Необработанное сообщение:", event.data);
        let msg;
        try {
            msg = JSON.parse(event.data);
            if (msg.type === "new_message") {
                if (String(msg.customer_id) === String(currentChatId)) {
                    appendMessage(msg.message, msg.message.role, msg.message.created_at);
                } 
                else {
                    showNotification(`Поступило новое сообщение от ${msg.customer_name}`);
                    const chatItem = document.querySelector(`.chat-item[data-customer-id="${msg.customer_id}"]`);
                    if (chatItem) {
                        chatItem.classList.add("new-message");
                    } else {
                        addChatListItem({
                            customer_id: msg.customer_id,
                            customer_name: msg.customer_name,
                            customer_avatar: '/chat/images/defaultavatar.png',
                            last_message: msg.message.text_response,
                            last_time: msg.message.created_at
                        });
                    }
                    if (document.getElementById('main-chat-list').classList.contains('hidden')) {
                        loadChats();
                    }
                }
            } else if (msg.type === "sent_message" && String(msg.customer_id) === String(currentChatId)) {
                appendMessage(msg.message, "business", msg.message.created_at);
            } else if (msg.type === "ai_response" && String(msg.customer_id) === String(currentChatId)) {
                appendMessage(msg.message, "assistant");
            }
        } catch (e) {
            console.error("Некорректный формат сообщения WebSocket:", event.data);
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
