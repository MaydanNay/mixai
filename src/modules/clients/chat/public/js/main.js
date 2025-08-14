import { sendMessage, resizeInput } from '/chat/js/chat.js';
import { initMediaDOM, openMediaModal } from '/chat/js/media.js';
import { appendMessage } from '/chat/js/messageRenderer.js';

// Нормализует attachments в формат {type, url, name?}
function normalizeAttachments(atts = []) {
    return atts.map(a => {
        if (!a) return null;
        if (typeof a === 'string') {
            const ext = a.split('.').pop().toLowerCase();
            if (['jpg','jpeg','png','gif','webp'].includes(ext)) return { type: 'image', url: a };
            if (['mp4','webm','mov'].includes(ext)) return { type: 'video', url: a };
            if (['mp3','wav','ogg','m4a'].includes(ext)) return { type: 'audio', url: a };
            return { type: 'file', url: a, name: a.split('/').pop() };
        } else {
            return { type: a.type || inferTypeFromUrl(a.url), url: a.url, name: a.name };
        }
    }).filter(Boolean);
}

function inferTypeFromUrl(url = '') {
    const ext = url.split('.').pop().toLowerCase();
    if (['jpg','jpeg','png','gif','webp'].includes(ext)) return 'image';
    if (['mp4','webm','mov'].includes(ext)) return 'video';
    if (['mp3','wav','ogg','m4a'].includes(ext)) return 'audio';
    return 'file';
}

document.addEventListener("DOMContentLoaded", async function () {
    const messageInput = document.getElementById("message-input");
    if (!messageInput) { console.error('message-input not found'); return; }
    
    const agentId = new URLSearchParams(location.search).get('agent_id') || '';
    const sendBtn = document.querySelector(".send-button");
    const chatApp = document.getElementById("chat-app");
    const customerId = chatApp.dataset.customerId;

    // Делегирование клика по картинкам/видео внутри .chat-messages — безопасно, элемент уже есть
    const chatMessagesEl = document.getElementById('chat-messages');
    if (chatMessagesEl) {
        chatMessagesEl.addEventListener('click', (e) => {
            const target = e.target;
            if (target.classList.contains('message-image') || target.tagName === 'VIDEO') {
                const wrapper = target.closest('.chat-message');
                if (!wrapper) return;
                const rawAttachments = wrapper.__msg?.attachments || [];
                const gallery = normalizeAttachments(rawAttachments);
                const clickedUrl = target.src || target.currentSrc;
                const idx = gallery.findIndex(it => it.url === clickedUrl);
                openMediaModal(gallery, Math.max(0, idx));
            }
        });
    }

    // 1) подтягиваем историю
    try {
        const url = `/chat/history/${customerId}` + (agentId ? `?agent_id=${encodeURIComponent(agentId)}` : '');
        const res = await fetch(url);
        if (res.ok) {
            const history = await res.json();
            const chatMessages = document.getElementById("chat-messages");
            history.forEach(msg => {
                // Ожидаемый формат элемента истории: { content/text_response, role, created_at, attachments? }
                // Если у вас поле content — нормализуем в text_response
                const messageObj = {};
                if (msg.text_response) messageObj.text_response = msg.text_response;
                else if (msg.content) messageObj.text_response = msg.content;
                if (msg.attachments) messageObj.attachments = msg.attachments;
                appendMessage(messageObj, msg.role === 'ai' ? 'assistant' : (msg.role || 'user'), msg.created_at);
            });
            chatMessages.scrollTop = chatMessages.scrollHeight;
        }
    } catch (e) {
        console.error("Не удалось загрузить историю:", e);
    }

    // Авто‑рост textarea
    messageInput.addEventListener("input", () => resizeInput(messageInput));

    // Добавлено: Enter для отправки
    messageInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    // Инициализируем общую логику медиа (initMediaDOM сам повесит обработчик на .attach-button)
    initMediaDOM();

    // Обработчик кнопки "Отправить" - используем sendMessage из chat.js
    sendBtn.addEventListener("click", sendMessage);

    const clearBtn = document.getElementById("clear-history");
    if (clearBtn) {
        clearBtn.addEventListener("click", async () => {
            if (!confirm("Вы уверены, что хотите очистить переписку с AI-агентом?")) return;
            try {
                const resp = await fetch(`/chat/history/${customerId}`, {
                    method: "DELETE",
                });
                if (!resp.ok) throw new Error(`Ошибка ${resp.status}`);

                // Успешно удалено - очищаем интерфейс
                const messages = document.getElementById("chat-messages");
                if (messages) messages.innerHTML = "";
                showNotification("История очищена");
            } catch (err) {
                console.error("Не удалось очистить историю:", err);
                showNotification("Ошибка при очистке истории");
            }
        });
    }
});