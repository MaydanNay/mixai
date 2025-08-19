import { openMediaModal, attachedFiles, renderAttachedPreviews, uploadAttachments } from '/chat/js/media.js';
import { sendMessage as wsSendMessage } from '/chat/js/chat_agent/stream.js';
import { appendMessage } from '/chat/js/messageRenderer.js';
import { inferTypeFromUrl } from '/chat/js/chatUtils.js';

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
    const messageFiles = getAttachedFiles().slice();
    if (!text && messageFiles.length === 0) return;

    // Собираем объект в формате appendMessage
    const messageObj = {};
    if (text) messageObj.text_response = text;
    if (messageFiles.length) {
        messageObj.attachments = messageFiles.map(f => {
            const isImage = !!(f.type && f.type.startsWith('image')) || inferTypeFromUrl(f.name || f.url) === 'image';
            return { type: isImage ? 'image' : (f.type || 'file'), url: f.url, name: f.name };
        });
    }

    // Пометим локально и отрисуем через appendMessage
    messageObj.__local = true;
    appendMessage(messageObj, 'user', Date.now());
    if (chatMessages) chatMessages.scrollTop = chatMessages.scrollHeight;

    // Сбрасываем UI сразу
    messageInput.value = "";
    clearAttachedFiles();
    const attachedContainer = document.getElementById("attached-media-container");
    if (attachedContainer) attachedContainer.innerHTML = "";
    resizeInput(messageInput);

    // Загружаем файлы и обновляем локальное сообщение реальными URL
    let uploadedAttachments = [];
    try {
        if (messageFiles.length > 0) {
            const uploadedUrls = await uploadAttachments(messageFiles);
            // uploadedAttachments = uploadedUrls.map((url, i) => ({
            //     url: it.url,
            //     name: it.name || messageFiles[i]?.name || url.split('/').pop(),
            //     type: (messageFiles[i] && messageFiles[i].type && messageFiles[i].type.startsWith('image')) ? 'image' : inferTypeFromUrl(url)
            // }));
            uploadedAttachments = uploaded.map((u, i) => {
                // если сервер вернул строку
                if (typeof u === 'string') {
                    return {
                    url: u,
                    name: messageFiles[i]?.name || u.split('/').pop(),
                    type: (messageFiles[i] && messageFiles[i].type && messageFiles[i].type.startsWith('image'))
                        ? 'image'
                        : inferTypeFromUrl(u)
                    };
                }
                // если сервер вернул объект {url,name}
                return {
                    url: u.url,
                    name: u.name || messageFiles[i]?.name || u.url.split('/').pop(),
                    type: (messageFiles[i] && messageFiles[i].type && messageFiles[i].type.startsWith('image'))
                        ? 'image'
                        : inferTypeFromUrl(u.url)
                };
            });
        }

        // Найти последнее локальное сообщение и заменить preview на реальные URL + корректный type
        const last = chatMessages ? chatMessages.querySelector('.chat-message.user:last-child') : null;
        if (last && last.__msg) {
            if (uploadedAttachments.length) {
                last.__msg.attachments = uploadedAttachments;
            }
            if (uploadedAttachments.length === 1 && uploadedAttachments[0].type === 'image') {
                const img = last.querySelector('img.message-image');
                if (img) img.src = uploadedAttachments[0].url;
            } else {
                const imgs = last.querySelectorAll('img.message-image');
                imgs.forEach((img, idx) => {
                    if (uploadedAttachments[idx]) img.src = uploadedAttachments[idx].url;
                });
            }
        }

        // Отправляем на сервер массив объектов (url,name,type) если есть, иначе отправляем исходные attachments
        const attachmentsToSend = uploadedAttachments.length ? uploadedAttachments : (messageObj.attachments || []);
        const ok = await wsSendMessage(text, attachmentsToSend);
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