import { openMediaModal } from "/chat/js/media.js";
import { attachedFiles as mediaAttachedFiles, renderAttachedPreviews, uploadAttachments } from '/chat/js/media.js';
import { sendMessage as wsSendMessage } from '/chat/js/stream.js';

// Функция авто-увеличения textarea
export function resizeInput(textarea) {
    textarea.style.height = "auto";
    textarea.style.height = textarea.scrollHeight + "px";
}

export function getAttachedFiles() {
    return mediaAttachedFiles;
}

export function addAttachedFile(fileData) {
    mediaAttachedFiles.push(fileData);
    renderAttachedPreviews();
}

export function clearAttachedFiles() {
    mediaAttachedFiles.length = 0;
    renderAttachedPreviews();
}

export async function sendMessage() {
    const messageInput = document.getElementById("message-input");
    const chatMessages = document.getElementById("chat-messages");
    const text = messageInput.value.trim();

    // Если нет текста и файлов - ничего не отправляем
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
        await wsSendMessage(text, attachmentUrls);

        // // Отправляем на сервер (можно адаптировать под WebSocket или HTTP API)
        // const payload = { message: text, attachments: attachmentUrls };
        // const response = await fetch('/chat', {
        //     method: 'POST',
        //     headers: { 'Content-Type': 'application/json' },
        //     body: JSON.stringify(payload),
        // });

        // if (!response.ok) throw new Error('Ошибка сети');

        // const data = await response.json();
        // const aiResponse = data.response;

        // // Создаём элемент для ответа чат-бота
        // const aiMessage = document.createElement("div");
        // aiMessage.classList.add("chat-message", "ai");
        // aiMessage.innerHTML = `
        //     <span class="message-text">${aiResponse}</span>
        //     <span class="message-time">${currentTime}</span>
        // `;
        // chatMessages.appendChild(aiMessage);
        // chatMessages.scrollTop = chatMessages.scrollHeight;
    } catch (error) {
        console.error('Ошибка при отправке сообщения:', error);
        const errorMessage = document.createElement("div");
        errorMessage.classList.add("chat-message", "error");
        errorMessage.textContent = "Ошибка: не удалось получить ответ от чат-бота";
        chatMessages.appendChild(errorMessage);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }
}