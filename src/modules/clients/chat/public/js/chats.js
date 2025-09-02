import { fetchChats } from '/chat/js/chatList.js';
import { backToChatList, currentChatId, clearHistory, deleteChat } from '/chat/js/chatDialog.js';
import { showContextMenu } from '/chat/js/contextMenu.js';
import { initMediaDOM, attachedFiles, uploadAttachments, renderAttachedPreviews } from '/chat/js/media.js';
import { socket, pendingOutgoing } from '/chat/js/socket.js';

// Автопредзагрузка аудио-иконок
;(() => {
    const basePath = '/mixlink/basic/images/';
    ['gray-play.svg','gray-pause.svg','white-play.svg','white-pause.svg']
        .forEach(name => {
            const img = new Image();
            img.src = basePath + name;
        });
})();

const messageInput = document.getElementById('message-input');
const chatMenuButton = document.getElementById('chatMenuButton');
const chatMenu = document.getElementById('chatMenu');
const chatMessages = document.getElementById('chat-messages');
const backButton = document.getElementById('backButton');
const clearHistoryOption = document.getElementById('clearHistoryOption');
const deleteChatOption = document.getElementById('deleteChatOption');

let isSending = false;

// Сброс высоты textarea
function resetInputHeight(el) {
    el.style.height = "26px";
    el.style.overflowY = "hidden";
}

// Авто-рост textarea
function resizeInput(el) {
    el.style.height = "auto";
    el.style.height = el.scrollHeight + "px";
    const maxH = 120;
    if (el.scrollHeight > maxH) {
        el.style.height = maxH + "px";
        el.style.overflowY = "scroll";
    }
}

// Отправка сообщения с текстом и файлами
async function sendMessage() {
    if (isSending) return;
    isSending = true;

    const text = messageInput.value.trim();
    const hasFiles = attachedFiles.length > 0;
    let attachmentUrls = [];

    if (!text && !hasFiles) {
        isSending = false;
        return;
    }
    try {
        if (hasFiles) {
            LoadingOverlay.show(chatMessages);
        }
        if (hasFiles) {
            attachmentUrls = await uploadAttachments(attachedFiles);
        }

        // сгенерировать простой уникальный ключ (можно заменить любой UUID)
        function genClientId() {
            return Date.now().toString(36) + '-' + Math.random().toString(36).slice(2,9);
        }
        const idempotencyKey = genClientId();
        pendingOutgoing.add(idempotencyKey);

        // Отправляем
        socket.send(JSON.stringify({
            customer_id: currentChatId,
            message: {
                text_response: text,
                attachments: attachmentUrls
            },
            idempotencyKey: idempotencyKey
        }));
        messageInput.value = "";
        resetInputHeight(messageInput);
        attachedFiles.length = 0;
        renderAttachedPreviews();

        try {
            // Получаем текущий открытый чат
            const activeId = (typeof window.getCurrentChatId === 'function') ? window.getCurrentChatId() : null;
            if (activeId) {
                const prefix = (typeof window.role !== 'undefined' && window.role === 'business') ? '/business' : '';
                const markUrl = `${prefix}/api/chats/${encodeURIComponent(activeId)}/mark_read`;
                fetch(markUrl, { 
                    method: 'POST', 
                    credentials: 'same-origin' 
                }).then(async resp => {
                    if (!resp.ok) {
                        const txt = await resp.text().catch(()=>'<no body>');
                        console.error('mark_read failed', resp.status, txt);
                        return;
                    }
                    try {
                        const existingItem = document.querySelector(`.chat-item[data-customer-id="${activeId}"]`);
                        if (existingItem) existingItem.classList.remove('unread');
                    } catch (e) { /* ignore */ }
                    try { fetchChats(); } catch (e) { console.warn('fetchChats failed', e); }
                }).catch(err => {
                    console.error('mark_read network error', err);
                });
            }
        } catch (e) {
            console.warn('post-send mark_read failed', e);
        }
    } catch (err) {
        console.error("Ошибка при отправке сообщения:", err);
    } finally {
        if (hasFiles) LoadingOverlay.hide(chatMessages);
        isSending = false;
    }
}

document.addEventListener("DOMContentLoaded", () => {
    initMediaDOM();

    if (backButton) backButton.addEventListener('click', () => backToChatList());
    if (messageInput) {
        messageInput.addEventListener("input", e => resizeInput(e.target));
        messageInput.addEventListener("keydown", e => {
            if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                sendMessage();
            }
        });
    }
    const sendButton = document.querySelector('.send-button');
    if (sendButton) sendButton.addEventListener("click", sendMessage);

    fetchChats();

    chatMenuButton.addEventListener('click', e => {
        e.stopPropagation();
        chatMenu.classList.toggle('hidden');
    });
    document.addEventListener('click', e => {
        if (!chatMenu.contains(e.target) && e.target !== chatMenuButton) {
            chatMenu.classList.add('hidden');
        }
    });
    clearHistoryOption.addEventListener('click', clearHistory);
    deleteChatOption.addEventListener('click', deleteChat);

    // Запретить copy внутри всего контейнера с сообщениями
    chatMessages.addEventListener('copy', e => e.preventDefault());

    // в начале, после получения chatMessages:
    chatMessages.addEventListener('contextmenu', e => {
        const wrapper = e.target.closest('.chat-message');
        if (!wrapper) return;
        e.preventDefault();
        e.stopPropagation();

        const message = wrapper.__msg;

        showContextMenu(e.pageX, e.pageY, wrapper, message);
    });
});