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

const messageInput      = document.getElementById('message-input');
const sendButton        = document.querySelector('.send-button');
const backButton        = document.getElementById('backButton');
const chatMenuButton    = document.getElementById('chatMenuButton');
const chatMenu          = document.getElementById('chatMenu');
const clearHistoryOption= document.getElementById('clearHistoryOption');
const deleteChatOption  = document.getElementById('deleteChatOption');
const chatMessages      = document.getElementById('chat-messages');

let isSending = false;

// const chatDialog = document.getElementById('chat-dialog');
// const messageInput = document.getElementById('message-input');
// const filterWrapper = document.querySelector('.filter-wrapper');
// const searchContainer = document.querySelector('.search-container');
// const searchOverlay = document.getElementById('search-overlay');
// const chatTitle = document.getElementById('chat-title');
// const dialogAvatar = document.getElementById('dialog-avatar');
// const socialIcon = document.getElementById('social-icon');

// const bottomNav = document.getElementById('bottomNav')

// // контекст‑меню
// const ctxMenu = document.getElementById('messageContextMenu');
// const ctxCopy = document.getElementById('ctxCopy');
// const ctxDelete = document.getElementById('ctxDelete');
// let  ctxTarget;

// export let chatsData = window.initialChats || [];
// let _socialFilter = "all";
// export const agentId = window.agentId;

// export let currentChatId = null;
// let currentChatService = null;
// let currentCustomerAvatar = null;
// let currentAudio = null;
// let currentImgElem  = null;

// function showContextMenu(x, y, wrapper, message) {
//     ctxTarget = { wrapper, message };
//     ctxMenu.style.top  = y + 'px';
//     ctxMenu.style.left = x + 'px';
//     ctxMenu.classList.remove('hidden');
// }

// function hideContextMenu() {
//     ctxMenu.classList.add('hidden');
//     ctxTarget = null;
// }

// // Повешенные ранее функции
// async function clearHistory() {
//     if (!currentChatId) return;
//     if (!confirm("Очистить историю чата?")) return;

//     try {
//         const resp = await fetch(`/api/chats/${currentChatId}/clear?agent_id=${agentId}`, {
//             method: 'POST'
//         });
//         if (!resp.ok) throw new Error();
//         chatMessages.innerHTML = '';
//         showNotification("История очищена");
//     } catch {
//         showNotification("Ошибка при очистке истории", true);
//     } finally {
//         chatMenu.classList.add('hidden');
//     }
// }

// async function deleteChat() {
//     if (!currentChatId) return;
//     if (!confirm("Удалить чат полностью?")) return;

//     try {
//         const resp = await fetch(`/api/chats/${currentChatId}?agent_id=${agentId}`, {
//             method: 'DELETE'
//         });
//         if (!resp.ok) throw new Error();
//         await backToChatList();
//         showNotification("Чат удалён");
//     } catch {
//         showNotification("Ошибка при удалении чата", true);
//     } finally {
//         chatMenu.classList.add('hidden');
//     }
// }

// export function getSocialFilter() {
//     return _socialFilter;
// }

// export function setSocialFilter(val) {
//     _socialFilter = val;
// }

// export function renderChats() {
//     mainChatList.innerHTML = "";

//     // Отфильтруем chatsData по socialFilter
//     const filtered = chatsData.filter(chat => {
//         const filter = getSocialFilter();
//         switch (filter) {
//             case "whatsapp": return chat.service === "whatsapp_business_account";
//             case "instagram": return chat.service === "instagram";
//             case "telegram": return chat.service === "telegram";
//             default: return true;
//         }
//     });

//     // рендерим отфильтрованный массив
//     filtered.forEach(chat => {
//         const lastMsg = chat.last_message || "Нет сообщений";
//         const lastTime = chat.last_time ? new Date(chat.last_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : "";
//         const el = document.createElement("div");
//         el.className = `chat-item${chat.unread ? " unread" : ""}`;
//         el.dataset.customerId = chat.customer_id;
//         el.onclick = () => navigateToChat(chat.customer_id, chat.customer_name, chat.customer_avatar, chat.service);
//         const socialIconSrc = iconMap[chat.service] || '';
//         el.innerHTML = `
//             <div class="avatar-wrapper-chat">
//                 <img src="${chat.customer_avatar}" alt="Avatar" class="chat-avatar">
//                 <img class="social-icon" src="${socialIconSrc}" alt="Social Icon" style="display: ${socialIconSrc ? 'block' : 'none'}">
//             </div>
//             <div class="chat-details">
//                 <p class="chat-name">${chat.customer_name}</p>
//                 <p class="chat-message">${lastMsg}</p>
//             </div>
//             <div class="chat-time">${lastTime}</div>
//         `;
//         mainChatList.appendChild(el);
//     });
// }

// // Функция для загрузки свежих данных
// async function fetchChats() {
//     try {
//         const resp = await fetch(`/api/chats?agent_id=${agentId}`);
//         if (!resp.ok) throw new Error("Не удалось получить чаты");
//         const data = await resp.json();
//         chatsData.length = 0;
//         chatsData.push(...data);
//         renderChats();
//     } catch (err) {
//         renderError(err);
//         showNotification("Ошибка обновления списка чатов");
//     }
// }

// // Открытие чата
// function openChat() {
//     mainChatList.classList.add('hidden');
//     chatDialog.classList.remove('hidden');
//     bottomNav.classList.add('hidden');
//     filterWrapper.classList.add('hidden');
//     searchContainer.classList.add('hidden');
//     searchOverlay.classList.add('hidden');

//     chatMenuButton.style.display = 'inline-block';
//     chatMenu.classList.add('hidden');
// }

// // Кнопка назад в список всех чатов
// async function backToChatList() {
//     mainChatList.classList.remove('hidden');
//     chatDialog.classList.add('hidden');
//     filterWrapper.classList.remove('hidden');
//     searchContainer.classList.remove('hidden');
//     bottomNav.classList.remove('hidden');
//     chatMessages.innerHTML = '';
//     await fetchChats();

//     chatMenuButton.style.display = 'none';
//     chatMenu.classList.add('hidden');
// }

// export function appendMessage(message, role, created_at = null) {
//     const wrapper = document.createElement("div");
//     wrapper.className = `chat-message ${role}`;
//     wrapper.__msg = message;

//     const contentDiv = document.createElement("div");
//     contentDiv.className = "message-content";

//     let hasImage = false;
//     let hasOnlyOneImage = false;

//     if (message.attachments && Array.isArray(message.attachments)) {
//         if (message.attachments.length === 1 && !message.text_response) {
//             const attachment = message.attachments[0];
//             if (typeof attachment === 'string') {
//                 const ext = attachment.split('.').pop().toLowerCase();
//                 if (['jpg', 'jpeg', 'png'].includes(ext)) {
//                     hasOnlyOneImage = true;
//                 }
//             } else if (typeof attachment === 'object' && attachment.type === 'image') {
//                 hasOnlyOneImage = true;
//             }
//         }
//         message.attachments.forEach(attachment => {
//             let mediaEl;
//             if (typeof attachment === 'object' && attachment.type && attachment.url) {
//                 if (attachment.type === 'image') {
//                     hasImage = true;
//                     wrapper.classList.add("image");
//                     mediaEl = document.createElement("img");
//                     mediaEl.src = attachment.url;
//                     mediaEl.className = "message-image";
//                     mediaEl.onclick = () => openMediaModal([{ type: "image", url: attachment.url }], 0);
//                 } else if (attachment.type === 'video') {
//                     mediaEl = document.createElement("video");
//                     mediaEl.src = attachment.url;
//                     mediaEl.className = "message-video";
//                     mediaEl.controls = true;
//                 } else if (attachment.type === 'audio' || (typeof attachment === 'string' && ['mp3', 'ogg', 'wav', 'm4a'].includes(attachment.split('.').pop().toLowerCase()))) {
//                     const audioUrl = typeof attachment === 'object' ? attachment.url : attachment;
//                     const sender = role;
//                     const duration = '0:00'; // Пока статично, можно добавить логику для получения длительности
//                     const time = created_at ? new Date(created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
//                     const progress = 0; // Можно обновлять при воспроизведении

//                     // Создаём контейнер для аудио
//                     mediaEl = document.createElement('div');
//                     mediaEl.className = `audio-message`;

//                     // Выбираем иконку Play в зависимости от отправителя
//                     const playIcon = sender === 'customer' ? 'gray-play.svg' : 'white-play.svg';
//                     const pauseIcon = sender === 'customer' ? 'gray-pause.svg' : 'white-pause.svg';

//                     // Вставляем HTML-структуру, соответствующую audio.css
//                     mediaEl.innerHTML = `
//                         <div class="audio-container">
//                             <div class="audio-top">
//                                 <button class="play-button" data-audio="${audioUrl}">
//                                     <img src="/mixlink/basic/images/${playIcon}" alt="Play">
//                                 </button>
//                                 <div class="waveform-container">
//                                     <div class="waveform">
//                                         <div class="waveform-progress" style="width: ${progress}%"></div>
//                                     </div>
//                                     <span class="audio-duration">${duration}</span>
//                                 </div>
//                             </div>
//                             <span class="message-time">${time}</span>
//                         </div>
//                     `;

//                     // Сразу сохраняем в дата-атрибутах иконки для этой кнопки:
//                     const playButton = mediaEl.querySelector('.play-button');
//                     const img = playButton.querySelector('img');
//                     playButton.dataset.playIcon  = playIcon;
//                     playButton.dataset.pauseIcon = pauseIcon;

//                     let audio = null;
//                     let isPlaying = false;

//                     // Обработчик для кнопки воспроизведения
//                     playButton.addEventListener('click', () => {
//                         // Если был старый плеер — останавливаем и возвращаем его свою Play-иконку
//                         if (currentAudio && currentAudio !== audio) {
//                             currentAudio.pause();
//                             if (currentImgElem) {
//                                 // const oldPlay = currentImgElem.dataset.playIcon;
//                                 const oldPlay = currentImgElem.closest('button').dataset.playIcon;
//                                 currentImgElem.src = `/mixlink/basic/images/${oldPlay}`;
//                                 currentImgElem.closest('button').classList.remove('playing');
//                             }
//                         }

//                         // Если свой аудио ещё не создан — создаём
//                         if (!audio) {
//                             audio = new Audio(audioUrl);
//                             audio.addEventListener('ended', () => {
//                                 isPlaying = false;
//                                 img.src = `/mixlink/basic/images/${playButton.dataset.playIcon}`;
//                                 playButton.classList.remove('playing');
//                             });
//                         }
//                         if (isPlaying) {
//                             audio.pause();
//                             img.src = `/mixlink/basic/images/${playButton.dataset.playIcon}`;
//                             playButton.classList.remove('playing');
//                             isPlaying = false;

//                             // сбрасываем иконку
//                             currentAudio = null;
//                             currentImgElem = null;
//                         } else {
//                             audio.play();
//                             img.src = `/mixlink/basic/images/${playButton.dataset.pauseIcon}`;
//                             playButton.classList.add('playing');
//                             isPlaying = true;

//                             // сохраняем как «текущий»
//                             currentAudio = audio;
//                             currentImgElem = img;
//                         }
//                     });
//                     contentDiv.appendChild(mediaEl);
//                 } else {
//                     mediaEl = document.createElement("div");
//                     mediaEl.className = "file-block";
//                     mediaEl.style.display = "flex";
//                     mediaEl.style.alignItems = "center";
//                     mediaEl.style.cursor = "pointer";
//                     mediaEl.style.padding = "10px";
//                     mediaEl.style.backgroundColor = "#1C1C1C";
//                     mediaEl.style.borderRadius = "5px";
//                     mediaEl.onclick = () => window.open(attachment.url, "_blank");

//                     // Выбираем иконку по расширению
//                     const ext = attachment.url.split('.').pop().toLowerCase();
//                     const icon = document.createElement("img");
//                     icon.src = fileIcons[ext] || fileIcons.default;
//                     icon.style.width = "30px";
//                     icon.style.height = "30px";
//                     icon.style.marginRight = "10px";

//                     // Название файла
//                     const fileName = document.createElement("span");
//                     fileName.textContent = attachment.url.split('/').pop();
//                     fileName.style.color = "#fff";

//                     mediaEl.appendChild(icon);
//                     mediaEl.appendChild(fileName);
//                 }
//             } else if (typeof attachment === 'string') {
//                 const ext = attachment.split('.').pop().toLowerCase();

//                 if (['jpg', 'jpeg', 'png'].includes(ext)) {
//                     hasImage = true;
//                     wrapper.classList.add("image");
//                     mediaEl = document.createElement("img");
//                     mediaEl.src = attachment;
//                     mediaEl.className = "message-image";
//                     mediaEl.onclick = () => openMediaModal([{ type: "image", url: attachment }], 0);
//                 } else if (['mp4', '3gp'].includes(ext)) {
//                     mediaEl = document.createElement("video");
//                     mediaEl.src = attachment;
//                     mediaEl.className = "message-video";
//                     mediaEl.controls = true;
//                 } else {
//                     mediaEl = document.createElement("div");
//                     mediaEl.className = "file-block";
//                     mediaEl.style.display = "flex";
//                     mediaEl.style.alignItems = "center";
//                     mediaEl.style.cursor = "pointer";
//                     mediaEl.style.padding = "10px";
//                     mediaEl.style.backgroundColor = "#1C1C1C";
//                     mediaEl.style.borderRadius = "5px";
//                     mediaEl.onclick = () => window.open(attachment, "_blank");

//                     const icon = document.createElement("img");
//                     icon.src = "/chat/images/pip.png";
//                     icon.style.width = "30px";
//                     icon.style.height = "30px";
//                     icon.style.marginRight = "10px";

//                     const fileName = document.createElement("span");
//                     fileName.textContent = attachment.split('/').pop();
//                     fileName.style.color = "#fff";

//                     mediaEl.appendChild(icon);
//                     mediaEl.appendChild(fileName);
//                 }
//             } else {
//                 console.error("Некорректный формат attachment:", attachment);
//                 return;
//             }
//             contentDiv.appendChild(mediaEl);
//         });
//     } else if (message.attachments) {
//         console.error("attachments не является массивом:", message.attachments);
//     }

//     if (hasOnlyOneImage) {
//         wrapper.classList.add('single-image');
//     } else if (hasImage) {
//         wrapper.classList.add('has-image');
//     }

//     if (message.text_response) {
//         const textSpan = document.createElement("span");
//         textSpan.className = "message-text";
//         textSpan.textContent = message.text_response;
//         contentDiv.appendChild(textSpan);
//     }
//     wrapper.appendChild(contentDiv);

//     // Добавление единой временной метки
//     const timeSpan = document.createElement("span");
//     timeSpan.className = "message-time";
//     timeSpan.textContent = created_at ? new Date(created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
//     wrapper.appendChild(timeSpan);

//     const frag = document.createDocumentFragment();
//     frag.appendChild(wrapper);

//     // 2) Лонг‑пресс на мобилке
//     let pressTimer;
//     wrapper.addEventListener('touchstart', e => {
//         pressTimer = setTimeout(() => {
//             const touch = e.touches[0];
//             showContextMenu(touch.pageX, touch.pageY, wrapper, message);
//         }, 600);
//     });
//     ['touchend','touchmove','touchcancel'].forEach(evt =>
//         wrapper.addEventListener(evt, () => clearTimeout(pressTimer))
//     );

//     chatMessages.appendChild(frag);
//     wrapper.scrollIntoView({ behavior: "smooth" });
// }

// // Переход в чат и загрузка истории
// export async function navigateToChat(customerId, customerName, customerAvatar, service) {
//     currentChatId = customerId;
//     currentChatService = service;
//     currentCustomerAvatar = customerAvatar;
//     openChat();
//     chatMessages.innerHTML = "";
//     chatTitle.textContent = customerName;
//     dialogAvatar.src = customerAvatar;

//     if (iconMap[service]) {
//         socialIcon.src = iconMap[service];
//         socialIcon.style.display = 'block';
//     } else {
//         socialIcon.src = '';
//         socialIcon.style.display = 'none';
//     }

//     // Снимаем статус "Непрочитано"
//     const chatItem = document.querySelector(`.chat-item[data-customer-id="${customerId}"]`);
//     if (chatItem) chatItem.classList.remove("unread");

//     try {
//         const resp = await fetch(`/${service}/${customerId}/messages?agent_id=${agentId}`);
//         if (!resp.ok) throw new Error();
//         const data = await resp.json();
        
//         data.history.forEach(msg => {
//             appendMessage(msg.message, msg.role, msg.created_at);
//         });

//         if (data.manual_response) {
//             if (data.expires_at) {
//                 const expiresAt = new Date(data.expires_at * 1000);
//                 const now = new Date();
//                 if (expiresAt > now) {
//                     chatInputContainer.classList.remove('hidden');
//                     toggleContainer.classList.add('hidden');
//                     manualResponseTimer.classList.remove('hidden');
//                     manualResponseBtn.classList.add('hidden');
//                     startTimer(expiresAt, chatInputContainer, manualResponseBtn, manualResponseTimer, timerCountdown);
//                 } else {
//                     chatInputContainer.classList.add('hidden');
//                     toggleContainer.classList.remove('hidden');
//                     manualResponseTimer.classList.add('hidden');
//                     manualResponseBtn.classList.remove('hidden');
//                 }
//             } else {
//                     chatInputContainer.classList.remove('hidden');
//                     toggleContainer.classList.add('hidden');
//                     manualResponseTimer.classList.remove('hidden');
//                     manualResponseBtn.classList.add('hidden');
//                     timerCountdown.textContent = "навсегда";
//                     // if (timerInterval) {
//                     //     clearInterval(timerInterval);
//                     //     timerInterval = null;
//                     // }
//                     stopTimer();
//                 }
//         } else {
//             chatInputContainer.classList.add('hidden');
//             toggleContainer.classList.remove('hidden');
//             manualResponseTimer.classList.add('hidden');
//             manualResponseBtn.classList.remove('hidden');
//         }
//     } catch (err) {
//         console.error("Ошибка загрузки истории:", err);
//         showNotification("Не удалось загрузить файлы");
//         chatInputContainer.classList.add('hidden');
//         manualResponseBtn.classList.remove('hidden');
//         manualResponseTimer.classList.add('hidden');
//         toggleContainer.classList.remove('hidden');
//         throw err;
//     }
//     enableManualMode(currentChatId, agentId);
// }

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
    if (sendButton) sendButton.addEventListener("click", sendMessage);
    renderChats();
    if (backButton) backButton.addEventListener('click', backToChatList);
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

    // // обработчики кнопок меню
    // ctxCopy.addEventListener('click', () => {
    //     if (!ctxTarget) return hideContextMenu();
    //     const txt = ctxTarget.wrapper.querySelector('.message-text')?.textContent || '';
    //     navigator.clipboard.writeText(txt).then(
    //         () => showNotification('Скопировано'),
    //         () => showNotification('Не удалось скопировать', true)
    //     );
    //     hideContextMenu();
    // });

    // ctxDelete.addEventListener('click', async () => {
    //     if (!ctxTarget) return hideContextMenu();
    //     const { wrapper, message } = ctxTarget;
    //     if (!confirm('Удалить сообщение?')) return hideContextMenu();
    //     try {
    //         const resp = await fetch(`/api/chats/${currentChatId}/messages/${message.id}?agent_id=${agentId}`, {
    //             method: 'DELETE'
    //         });
    //         if (!resp.ok) throw new Error();
    //         wrapper.remove();
    //         showNotification('Сообщение удалено');
    //     } catch {
    //         showNotification('Ошибка при удалении', true);
    //     }
    //     hideContextMenu();
    // });

    // // прятать меню при клике вне
    // document.addEventListener('click', e => {
    //     if (!ctxMenu.contains(e.target)) hideContextMenu();
    // });
});