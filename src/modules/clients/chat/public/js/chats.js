import { initMediaDOM, attachedFiles, openMediaModal, renderAttachedPreviews } from '/chat/js/media.js';

let currentChatId = null;
let currentChatService = null;
let currentCustomerAvatar = null;
let chatsData = window.initialChats || [];

// Функция для загрузки свежих данных
async function fetchChats() {
    try {
        const resp = await fetch(`/api/chats?agent_id=${agentId}`);
        if (!resp.ok) throw new Error("Не удалось получить чаты");
        const data = await resp.json();
        chatsData.length = 0;
        chatsData.push(...data);
        renderChats();
    } catch (err) {
        renderError(err);
        showNotification("Ошибка обновления списка чатов");
    }
}

function renderChats() {
    const list = document.getElementById("main-chat-list");
    list.innerHTML = "";

    // Отфильтруем chatsData по socialFilter
    const filtered = chatsData.filter(chat => {
        switch (socialFilter) {
            case "whatsapp":
                return chat.service === "whatsapp_business_account";
            case "instagram":
                return chat.service === "instagram";
            case "telegram":
                return chat.service === "telegram";
            case "all":
            default:
                return true;
        }
    });

    // рендерим отфильтрованный массив
    filtered.forEach(chat => {
        const lastMsg = chat.last_message || "Нет сообщений";
        const lastTime = chat.last_time 
            ? new Date(chat.last_time)
                .toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
            : "";
        const el = document.createElement("div");
        el.className = `chat-item${chat.unread ? " unread" : ""}`;
        el.dataset.customerId = chat.customer_id;
        el.onclick = () => navigateToChat(chat.customer_id, chat.customer_name, chat.customer_avatar, chat.service);
        const socialIconSrc = iconMap[chat.service] || '';
        el.innerHTML = `
            <div class="avatar-wrapper-chat">
                <img src="${chat.customer_avatar}" alt="Avatar" class="chat-avatar">
                <img class="social-icon" src="${socialIconSrc}" alt="Social Icon" style="display: ${socialIconSrc ? 'block' : 'none'}">
            </div>
            <div class="chat-details">
                <p class="chat-name">${chat.customer_name}</p>
                <p class="chat-message">${lastMsg}</p>
            </div>
            <div class="chat-time">${lastTime}</div>
        `;
        list.appendChild(el);
    });
}

function addChatListItem({ customer_id, customer_name, customer_avatar, last_message, last_time, service, unread }) {
    const list = document.getElementById("main-chat-list");
    const item = document.createElement("div");
    item.className = "chat-item";
    item.dataset.customerId = customer_id;
    
    const socialIconSrc = iconMap[service] || '';
    const avatarWrapper = document.createElement("div");
    avatarWrapper.className = "avatar-wrapper-chat";
    avatarWrapper.innerHTML = `
        <img src="${customer_avatar}" class="chat-avatar">
        <img class="social-icon" src="${socialIconSrc}" alt="Social Icon" style="display: ${socialIconSrc ? 'block' : 'none'}">
    `;

    // Создаём chat-details (вместо chat-info)
    const chatDetails = document.createElement("div");
    chatDetails.className = "chat-details";
    chatDetails.innerHTML = `
        <p class="chat-name">${customer_name}</p>
        <p class="chat-last-message">${last_message}</p>
    `;

    // Создаём chat-time как div (вместо span)
    const timeDiv = document.createElement("div");
    timeDiv.className = "chat-time";
    timeDiv.textContent = new Date(last_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    // Добавляем все части в item
    item.appendChild(avatarWrapper);
    item.appendChild(chatDetails);
    item.appendChild(timeDiv);
    item.onclick = () => navigateToChat(customer_id, customer_name, customer_avatar, service);
    
    if (unread) item.classList.add("unread");

    list.prepend(item);
}

// 1) Определяем openChat
function openChat() {
    // Скрываем список диалогов и показываем окно переписки
    document.getElementById('main-chat-list').classList.add('hidden');
    document.getElementById('chat-dialog').classList.remove('hidden');

    // Прячем нижнюю навигацию
    document.getElementById('bottomNav').classList.add('hidden');

    // Прячем фильтр, поиск и оверлой поиска
    document.querySelector('.filter-wrapper').classList.add('hidden');
    document.querySelector('.search-container').classList.add('hidden');
    document.getElementById('search-overlay').classList.add('hidden');
}

async function backToChatList() {
    // Показываем фильтр и поиск
    document.querySelector('.filter-wrapper').classList.remove('hidden');
    document.querySelector('.search-container').classList.remove('hidden');

    // Прячем окно диалога
    document.getElementById('chat-dialog').classList.add('hidden');

    // Показываем нижнюю навигацию
    document.getElementById('bottomNav').classList.remove('hidden');

    // Показываем список диалогов
    document.getElementById('main-chat-list').classList.remove('hidden');

    // Чистим историю сообщений
    document.getElementById('chat-messages').innerHTML = '';

    // Перезагружаем список чатов
    await fetchChats();
}

function appendMessage(message, role, created_at = null) {
    const container = document.getElementById("chat-messages");
    const wrapper = document.createElement("div");
    wrapper.className = `chat-message ${role}`;

    const contentDiv = document.createElement("div");
    contentDiv.className = "message-content";

    let hasImage = false;
    let hasOnlyOneImage = false;

    if (message.attachments && Array.isArray(message.attachments)) {
        if (message.attachments.length === 1 && !message.text_response) {
            const attachment = message.attachments[0];
            if (typeof attachment === 'string') {
                const ext = attachment.split('.').pop().toLowerCase();
                if (['jpg', 'jpeg', 'png'].includes(ext)) {
                    hasOnlyOneImage = true;
                }
            } else if (typeof attachment === 'object' && attachment.type === 'image') {
                hasOnlyOneImage = true;
            }
        }
        message.attachments.forEach(attachment => {
            let mediaEl;
            if (typeof attachment === 'object' && attachment.type && attachment.url) {
                if (attachment.type === 'image') {
                    hasImage = true;
                    wrapper.classList.add("image");
                    mediaEl = document.createElement("img");
                    mediaEl.src = attachment.url;
                    mediaEl.className = "message-image";
                    mediaEl.onclick = () => openMediaModal([{ type: "image", url: attachment.url }], 0);
                } 
                else if (attachment.type === 'video') {
                    mediaEl = document.createElement("video");
                    mediaEl.src = attachment.url;
                    mediaEl.className = "message-video";
                    mediaEl.controls = true;
                } 
                else if (attachment.type === 'audio' || (typeof attachment === 'string' && ['mp3', 'ogg', 'wav', 'm4a'].includes(attachment.split('.').pop().toLowerCase()))) {
                    const audioUrl = typeof attachment === 'object' ? attachment.url : attachment;
                    const sender = role;
                    const duration = '0:00'; // Пока статично, можно добавить логику для получения длительности
                    const time = created_at ? new Date(created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
                    const progress = 0; // Можно обновлять при воспроизведении

                    // Создаём контейнер для аудио
                    mediaEl = document.createElement('div');
                    mediaEl.className = `audio-message`;

                    // Выбираем иконку Play в зависимости от отправителя
                    const playIcon = sender === 'customer' ? 'gray-play.svg' : 'white-play.svg';
                    const pauseIcon = sender === 'customer' ? 'gray-pause.svg' : 'white-pause.svg';

                    // Вставляем HTML-структуру, соответствующую audio.css
                    mediaEl.innerHTML = `
                        <div class="audio-container">
                            <div class="audio-top">
                                <button class="play-button" data-audio="${audioUrl}">
                                    <img src="/mixlink/basic/images/${playIcon}" alt="Play">
                                </button>
                                <div class="waveform-container">
                                    <div class="waveform">
                                        <div class="waveform-progress" style="width: ${progress}%"></div>
                                    </div>
                                    <span class="audio-duration">${duration}</span>
                                </div>
                            </div>
                            <span class="message-time">${time}</span>
                        </div>
                    `;
                    const playButton = mediaEl.querySelector('.play-button');
                    const img = playButton.querySelector('img');
                    let audio = null;
                    let isPlaying = false;

                    // Обработчик для кнопки воспроизведения
                    playButton.addEventListener('click', () => {
                        if (!audio) {
                            audio = new Audio(audioUrl);
                            audio.addEventListener('ended', () => {
                                isPlaying = false;
                                img.src = `/mixlink/basic/images/${playIcon}`;
                                playButton.classList.remove('playing');
                            });
                        }
                        if (isPlaying) {
                            audio.pause();
                            img.src = `/mixlink/basic/images/${pauseIcon}`;
                            isPlaying = false;
                            playButton.classList.remove('playing');
                        } else {
                            audio.play();
                            img.src = `/mixlink/basic/images/${playIcon}`;
                            isPlaying = true;
                            playButton.classList.add('playing');
                        }
                    });
                    contentDiv.appendChild(mediaEl);
                }
                else {
                    mediaEl = document.createElement("div");
                    mediaEl.className = "file-block";
                    mediaEl.style.display = "flex";
                    mediaEl.style.alignItems = "center";
                    mediaEl.style.cursor = "pointer";
                    mediaEl.style.padding = "10px";
                    mediaEl.style.backgroundColor = "#1C1C1C";
                    mediaEl.style.borderRadius = "5px";
                    mediaEl.onclick = () => window.open(attachment.url, "_blank");

                    const icon = document.createElement("img");
                    icon.src = "/chat/images/pip.png";
                    icon.style.width = "30px";
                    icon.style.height = "30px";
                    icon.style.marginRight = "10px";

                    const fileName = document.createElement("span");
                    fileName.textContent = attachment.url.split('/').pop();
                    fileName.style.color = "#fff";

                    mediaEl.appendChild(icon);
                    mediaEl.appendChild(fileName);
                }
            } else if (typeof attachment === 'string') {
                const ext = attachment.split('.').pop().toLowerCase();
                if (['jpg', 'jpeg', 'png'].includes(ext)) {
                    hasImage = true;
                    wrapper.classList.add("image");
                    mediaEl = document.createElement("img");
                    mediaEl.src = attachment;
                    mediaEl.className = "message-image";
                    mediaEl.onclick = () => openMediaModal([{ type: "image", url: attachment }], 0);
                } 
                else if (['mp4', '3gp'].includes(ext)) {
                    mediaEl = document.createElement("video");
                    mediaEl.src = attachment;
                    mediaEl.className = "message-video";
                    mediaEl.controls = true;
                } 
                else {
                    mediaEl = document.createElement("div");
                    mediaEl.className = "file-block";
                    mediaEl.style.display = "flex";
                    mediaEl.style.alignItems = "center";
                    mediaEl.style.cursor = "pointer";
                    mediaEl.style.padding = "10px";
                    mediaEl.style.backgroundColor = "#1C1C1C";
                    mediaEl.style.borderRadius = "5px";
                    mediaEl.onclick = () => window.open(attachment, "_blank");

                    const icon = document.createElement("img");
                    icon.src = "/chat/images/pip.png";
                    icon.style.width = "30px";
                    icon.style.height = "30px";
                    icon.style.marginRight = "10px";

                    const fileName = document.createElement("span");
                    fileName.textContent = attachment.split('/').pop();
                    fileName.style.color = "#fff";

                    mediaEl.appendChild(icon);
                    mediaEl.appendChild(fileName);
                }
            } else {
                console.error("Некорректный формат attachment:", attachment);
                return;
            }
            contentDiv.appendChild(mediaEl);
        });
    } else if (message.attachments) {
        console.error("attachments не является массивом:", message.attachments);
    }

    if (hasOnlyOneImage) {
        wrapper.classList.add('single-image');
    } else if (hasImage) {
        wrapper.classList.add('has-image');
    }

    if (message.text_response) {
        const textSpan = document.createElement("span");
        textSpan.className = "message-text";
        textSpan.textContent = message.text_response;
        contentDiv.appendChild(textSpan);
    }
    wrapper.appendChild(contentDiv);

    // Добавление единой временной метки
    const timeSpan = document.createElement("span");
    timeSpan.className = "message-time";
    timeSpan.textContent = created_at ? new Date(created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    wrapper.appendChild(timeSpan);

    container.appendChild(wrapper);
    wrapper.scrollIntoView({ behavior: "smooth" });
}

// Переход в чат и загрузка истории
async function navigateToChat(customerId, customerName, customerAvatar, service) {
    currentChatId = customerId;
    currentChatService = service;
    currentCustomerAvatar = customerAvatar;

    openChat();

    const container = document.getElementById("chat-messages");
    container.innerHTML = "";
    document.getElementById("chat-title").textContent = customerName;
    document.getElementById("dialog-avatar").src = customerAvatar;
    const socialIcon = document.getElementById("social-icon");
    if (iconMap[service]) {
        socialIcon.src = iconMap[service];
        socialIcon.style.display = 'block';
    } else {
        socialIcon.src = '';
        socialIcon.style.display = 'none';
    }

    // Снимаем статус "непрочитано"
    const chatItem = document.querySelector(`.chat-item[data-customer-id="${customerId}"]`);
    if (chatItem) {
        chatItem.classList.remove("unread");
    }

    const chatInputContainer = document.querySelector(".chat-input-container");
    const manualResponseBtn = document.getElementById("manual-response-btn");
    const timerDiv = document.getElementById("manual-response-timer");
    const toggleContainer = document.querySelector('.ai-toggle-container');
    const timerCountdown = document.getElementById("timer-countdown");

    try {
        const resp = await fetch(`/${service}/${customerId}/messages?agent_id=${agentId}`);
        if (!resp.ok) throw new Error();
        const data = await resp.json();
        
        data.history.forEach(msg => {
            appendMessage(msg.message, msg.role, msg.created_at);
        });

        if (data.manual_response) {
            if (data.expires_at) {
                const expiresAt = new Date(data.expires_at * 1000);
                const now = new Date();
                if (expiresAt > now) {
                    chatInputContainer.classList.remove('hidden');
                    toggleContainer.classList.add('hidden');
                    timerDiv.classList.remove('hidden');
                    manualResponseBtn.classList.add('hidden');
                    startTimer(expiresAt, chatInputContainer, manualResponseBtn, timerDiv, timerCountdown);
                } else {
                    chatInputContainer.classList.add('hidden');
                    toggleContainer.classList.remove('hidden');
                    timerDiv.classList.add('hidden');
                    manualResponseBtn.classList.remove('hidden');
                }
            } else {
                    chatInputContainer.classList.remove('hidden');
                    toggleContainer.classList.add('hidden');
                    timerDiv.classList.remove('hidden');
                    manualResponseBtn.classList.add('hidden');
                    timerCountdown.textContent = "навсегда";
                    if (timerInterval) {
                        clearInterval(timerInterval);
                        timerInterval = null;
                    }
                }
        } else {
            chatInputContainer.classList.add('hidden');
            toggleContainer.classList.remove('hidden');
            timerDiv.classList.add('hidden');
            manualResponseBtn.classList.remove('hidden');
        }
    } catch (err) {
        console.error("Ошибка загрузки истории:", err);
        showNotification("Не удалось загрузить файлы");
        chatInputContainer.classList.add('hidden');
        manualResponseBtn.classList.remove('hidden');
        timerDiv.classList.add('hidden');
        toggleContainer.classList.remove('hidden');
        throw err;
    }
    
    // Обработчик Enter для отправки
    document.getElementById("message-input").addEventListener("keydown", e => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });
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

// Сброс высоты textarea
function resetInputHeight(el) {
    el.style.height = "26px";
    el.style.overflowY = "hidden";
}

// Функция для загрузки прикреплённых файлов и получения их URL
async function uploadAttachments(files) {
    const uploadedUrls = [];
    for (const file of files) {
        const formData = new FormData();
        const blob = await fetch(file.url).then(res => res.blob());
        formData.append("file", blob, file.name || `file-${Date.now()}`);
        const resp = await fetch("/api/upload_attachment", {
            method: "POST",
            body: formData
        });
        if (!resp.ok) throw new Error("Ошибка загрузки файла");
        const data = await resp.json();
        uploadedUrls.push(data.url);
    }
    return uploadedUrls;
}

// Отправка сообщения с текстом и файлами
let isSending = false;
async function sendMessage() {
    if (isSending) {
        console.log("Отправка уже в процессе, пропускаем");
        return;
    }
    isSending = true;
    try {
        const inp = document.getElementById("message-input");
        const text = inp.value.trim();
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

        inp.value = "";
        resetInputHeight(inp);
        // attachedFiles = [];
        attachedFiles.length = 0;
        renderAttachedPreviews();
    } catch (err) {
        console.error("Ошибка при отправке сообщения:", err);
    } finally {
        isSending = false;
    }
}

document.addEventListener("DOMContentLoaded", () => {
    initMediaDOM(sendMessage);

    const inp = document.getElementById("message-input");
    if (inp) {
        inp.addEventListener("input", e => resizeInput(e.target));
        inp.addEventListener("keydown", e => {
            if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                sendMessage();
            }
        });
    }
    fetchChats();
});