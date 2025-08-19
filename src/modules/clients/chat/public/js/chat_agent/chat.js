import { openMediaModal, attachedFiles, renderAttachedPreviews, uploadAttachments } from '/chat/js/media.js';
import { sendMessage as wsSendMessage } from '/chat/js/chat_agent/stream.js';
import { appendMessage } from '/chat/js/messageRenderer.js';

// Функция авто-увеличения textarea
export function resizeInput(textarea) {
    textarea.style.height = "auto";
    textarea.style.height = textarea.scrollHeight + "px";
}

export function getAttachedFiles() {
    return attachedFiles;
}

export function addAttachedFile(fileData) {
    attachedFiles.push(fileData);
    renderAttachedPreviews();
}

export function clearAttachedFiles() {
    attachedFiles.length = 0;
    renderAttachedPreviews();
}

export async function sendMessage() {
    const messageInput = document.getElementById("message-input");
    if (!messageInput) { console.error('message-input not found'); return; }

    const text = messageInput.value.trim();
    const messageFiles = getAttachedFiles().slice();
    if (!text && messageFiles.length === 0) return;

    // Собираем объект в формате, который ожидает appendMessage
    const messageObj = {};
    if (text) messageObj.text_response = text;
    if (messageFiles.length) {
        messageObj.attachments = messageFiles.map(f => ({
            type: f.type || (f.url ? (f.url.split('.').pop().toLowerCase()) : 'file'),
            url: f.url,
            name: f.name
        }));
    }

    // Рендерим через appendMessage чтобы получить тот же DOM/классы что и при загрузке истории
    appendMessage(messageObj, 'customer', Date.now());

    // Скроллим
    const chatMessages = document.getElementById("chat-messages");
    if (chatMessages) {
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    // Очищаем поле ввода и превью
    messageInput.value = "";
    clearAttachedFiles();
    const attachedContainer = document.getElementById("attached-media-container");
    if (attachedContainer) attachedContainer.innerHTML = "";
    resizeInput(messageInput);

    // Загрузка файлов и отправка на сервер
    try {
        let attachmentUrls = [];
        if (messageFiles.length > 0) {
            attachmentUrls = await uploadAttachments(messageFiles);
        }

        const ok = await wsSendMessage(text, attachmentUrls);
        if (!ok && typeof showNotification === 'function') {
            showNotification('Сообщение поставлено в очередь - соединение временно недоступно');
        }
    } catch (error) {
        console.error('Ошибка при отправке сообщения:', error);
        const errorMessage = document.createElement("div");
        errorMessage.classList.add("chat-message", "error");
        errorMessage.textContent = "Ошибка: не удалось получить ответ от чат-бота";
        if (chatMessages) {
            chatMessages.appendChild(errorMessage);
            chatMessages.scrollTop = chatMessages.scrollHeight;
        }
    }
}
