import { openMediaModal, attachedFiles, renderAttachedPreviews, uploadAttachments } from '/chat/js/media.js';
import { sendMessage as wsSendMessage } from '/chat/js/stream.js';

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
    
    const chatMessages = document.getElementById("chat-messages");
    const text = messageInput.value.trim();
    if (!text && getAttachedFiles().length === 0) return;

    // Создаём элемент сообщения пользователя
    const newMessage = document.createElement("div");
    newMessage.classList.add("chat-message", "user");
    const currentTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    if (text) {
        const textNode = document.createElement("div");
        textNode.classList.add("message-text");
        textNode.textContent = text;
        newMessage.appendChild(textNode);

        const timeNode = document.createElement("span");
        timeNode.classList.add("message-time");
        timeNode.textContent = currentTime;
        newMessage.appendChild(timeNode);
    }

    // Добавляем прикреплённые файлы (если есть)
    const messageFiles = getAttachedFiles().slice();
    messageFiles.forEach((fileData, index) => {
        const isImage = fileData.type && fileData.type.startsWith("image");
        const mediaElement = document.createElement(isImage ? "img" : "video");
        mediaElement.src = fileData.url;
        mediaElement.style.maxWidth = "200px";
        mediaElement.style.display = "block";
        mediaElement.style.marginTop = "5px";
        if (!isImage) mediaElement.controls = true;
        mediaElement.style.cursor = "pointer";
        mediaElement.addEventListener("click", () => openMediaModal(messageFiles, index));
        newMessage.appendChild(mediaElement);
    });

    chatMessages.appendChild(newMessage);
    chatMessages.scrollTop = chatMessages.scrollHeight;

    // Очищаем поле ввода и прикреплённые файлы
    messageInput.value = "";
    clearAttachedFiles();
    const attachedContainer = document.getElementById("attached-media-container");
    if (attachedContainer) attachedContainer.innerHTML = "";
    resizeInput(messageInput);

    // Отправляем сообщение на сервер (текст + файлы)
    try {
        let attachmentUrls = [];
        if (messageFiles.length > 0) {
            attachmentUrls = await uploadAttachments(messageFiles);
        }

        const ok = await wsSendMessage(text, attachmentUrls);
        if (!ok && typeof showNotification === 'function') {
            showNotification('Сообщение поставлено в очередь — соединение временно недоступно');
        }
    } catch (error) {
        console.error('Ошибка при отправке сообщения:', error);
        const errorMessage = document.createElement("div");
        errorMessage.classList.add("chat-message", "error");
        errorMessage.textContent = "Ошибка: не удалось получить ответ от чат-бота";
        chatMessages.appendChild(errorMessage);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }
}