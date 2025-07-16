import { fetchChats, renderChats } from '/chat/js/chatList.js';
import { backToChatList, currentChatId, clearHistory, deleteChat } from '/chat/js/chatDialog.js';
import { showContextMenu } from '/chat/js/contextMenu.js';
import { initMediaDOM, attachedFiles, uploadAttachments, renderAttachedPreviews } from '/chat/js/media.js';
import { socket } from '/chat/js/socket.js';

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
const clearHistoryOption = document.getElementById('clearHistoryOption');
const deleteChatOption = document.getElementById('deleteChatOption');
const chatMessages = document.getElementById('chat-messages');

let isSending = false;

// Сброс высоты textarea
function resetInputHeight(el) {
    el.style.height = "26px";
    el.style.overflowY = "hidden";
}

// Отправка сообщения с текстом и файлами
async function sendMessage() {
    if (isSending) {
        console.log("Отправка уже в процессе, пропускаем");
        return;
    }
    isSending = true;
    try {
        const text = messageInput.value.trim();
        if (!text && attachedFiles.length === 0) {
            isSending = false;
            return;
        }

        let attachmentUrls = [];
        if (attachedFiles.length > 0) {
            attachmentUrls = await uploadAttachments(attachedFiles);
        }

        socket.send(JSON.stringify({
            customer_id: currentChatId,
            message: {
                text_response: text,
                attachments: attachmentUrls
            }
        }));

        messageInput.value = "";
        resetInputHeight(messageInput);
        attachedFiles.length = 0;
        renderAttachedPreviews();
    } catch (err) {
        console.error("Ошибка при отправке сообщения:", err);
    } finally {
        isSending = false;
    }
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

document.addEventListener("DOMContentLoaded", () => {
    initMediaDOM();

    // Авто‑рост и обработчик Enter для отправки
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
    renderChats();

    // const backButton = document.getElementById('backButton');
    // if (backButton) backButton.addEventListener('click', () => {
    //     console.log("Back button clicked");
    //     backToChatList();
    // });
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

        // если вам нужен оригинальный message-объект:
        const message = wrapper.__msg;

        showContextMenu(e.pageX, e.pageY, wrapper, message);
    });
});