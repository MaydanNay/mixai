# mixai
Python 3.13.2

Команда запуска:
uvicorn src.app:app --host 0.0.0.0 --port 8080

# Docker
docker-compose -f docker/docker-compose.yml down
docker-compose -f docker/docker-compose.yml up --build -d
docker-compose -f docker/docker-compose.yml logs -f app

<!-- docker-compose -f docker/docker-compose.yml up -d --build --force-recreate app -->

# Docker - продакшн для полного перезапуска
./deploy.sh

# Docker - продакшн
cd mixai
git pull origin main
docker compose -f docker/docker-compose.prod.yml up -d --build --force-recreate app
docker compose -f docker/docker-compose.prod.yml logs -f app

# GitHub
git add .
git commit -m "m"
git push -u origin main

# Сервер
git pull origin main
pm2 restart 0
pm2 logs 0











Супер, теперь мне нужно реализовать удаление диалога, чтобы пользователь мог удалять чат или очистить историю по желанию

chats.html
{% extends "basic/html/mixlink-base.html" %}

{% block title %}
    Диалоги | MixNet
{% endblock %}

{% block extra_css %}
    <link rel="stylesheet" href="/chat/css/chats.css">
    <link rel="stylesheet" href="/chat/css/chat.css">
    <link rel="stylesheet" href="/chat/css/search.css">
    <link rel="stylesheet" href="/chat/css/attach.css">
    <link rel="stylesheet" href="/chat/css/gallery.css">
    <link rel="stylesheet" href="/chat/css/filter.css">
    <link rel="stylesheet" href="/chat/css/social-icon.css">
    <link rel="stylesheet" href="/chat/css/audio.css">
    <link rel="stylesheet" href="/mixlink/basic/css/buttom-nav.css">
    <style>
        #manual-response-timer {
            text-align: center;
            margin: 10px;
            font-size: 14px;
            color: #737373;
            border-top: 1px solid #1C1C1C;
            padding-top: 10px;
        }
        #disable-manual-mode {
            margin-left: 10px;
            padding: 5px 10px;
            border-radius: 25px;
            background-color: #cfcfcf;
            color: rgb(7, 7, 7);
            border: none;
            cursor: pointer;
            transition: background-color 0.3s;
        }
        #disable-manual-mode:hover {
            background-color: #333;
            color: #cfcfcf
        }
        .chat-item.unread {
            font-weight: bold;
            background-color: #2b2b2b;
            border-radius: 10px;
        }
    </style>
    <link rel="stylesheet" href="/mixlink/basic/css/ai-toggle.css">
{% endblock %}

{% block content %}
    <div class="filter-wrapper">
        <div class="filter-toggle" id="filterToggle">
            <div class="filter-header">
                <h2>Фильтр</h2>
                <button class="filter-icon">
                    <img src="/chat/images/filter-icon.svg" alt="filter">
                </button>
                <button class="filter-close">
                    <img src="/mixlink/basic/images/close_black.svg" alt="Закрыть">
                </button>
            </div>
            <div class="filter-content">
                <p>Соцсеть:</p>
                <div class="filter-buttons">
                    <button class="filter-btn all active">Все чаты</button>
                    <button class="filter-btn whatsapp">WhatsApp</button>
                    <button class="filter-btn instagram">Instagram</button>
                    <button class="filter-btn telegram">Telegram</button>
                </div>
                <p>Статус:</p>
                <div class="filter-buttons">
                    <button class="filter-btn">Прочитанное</button>
                    <button class="filter-btn">Непрочитанные</button>
                </div>
            </div>
        </div>
    </div>

    <div class="search-container">
        <input type="text" id="search-input" placeholder="Поиск">
        <img src="/chat/images/search.png" alt="Search" class="search-icon">
    </div>

    <!-- Основной список чатов -->
    <div class="chat-list" id="main-chat-list">
        <!-- Чаты будут добавляться сюда -->
    </div>

    <!-- Оверлей поиска -->
    <div class="search-overlay hidden" id="search-overlay">
        <div class="search-results" id="search-results">
            <p class="no-results">Введите имя или сообщение для поиска</p>
        </div>
    </div>

    <div class="chat-dialog hidden" id="chat-dialog">
        <div class="chat2-header">
            <button class="back-button" id="backButton">
                <img src="/chat/images/back.png" alt="Back" class="back-icon">
            </button>
        </div>
        
        <div class="chat-dialog-header">
            <div class="avatar-wrapper-chat">
                <img src="/chat/images/defaultavatar.png" alt="Avatar" class="dialog-avatar" id="dialog-avatar">
                <img id="social-icon" class="social-icon" src="" alt="Social Icon">
            </div>
            <div class="chat-info">
                <p class="chat-name" id="chat-title"></p>
                <p class="chat-status">Был(а) недавно</p>
            </div>
        </div>

        <div class="chat-messages" id="chat-messages">
            <!-- Сообщения будут добавляться сюда -->
        </div>

        <div id="manual-response-timer" class="hidden">
            AI-агент отключен на: <span id="timer-countdown"></span>
            <button id="disable-manual-mode">Включить AI-агента</button>
        </div>

        <div class="ai-toggle-container">
            <p class="ai-status-text">AI-агент активен</p>
            <div class="ai-toggle-buttons">
                <button class="manual-reply-button" id="manual-response-btn">
                    Отвечу сам
                </button>
                <div class="timer-dropdown">
                    <button class="timer-button" id="timer-button">
                        <img src="/mixlink/basic/images/timer.svg"> на 30 мин 
                    </button>
                    <ul class="timer-options hidden" id="timer-options">
                        <li>5 мин</li>
                        <li>15 мин</li>
                        <li>30 мин</li>
                        <li>1 час</li>
                        <li>3 часа</li>
                        <li>Навсегда</li>
                    </ul>
                </div>
            </div>
        </div>

        <div class="chat-input-container hidden">
            <button class="attach-button">
                <img src="/chat/images/pip.png" alt="Attach" class="attach-icon">
            </button>
            <div class="attached-media-container" id="attached-media-container"></div>
            <textarea id="message-input" placeholder="Введите сообщение"></textarea>
            <button class="send-button">
                <img src="/chat/images/send.png" alt="Send" class="send-icon">
            </button>
        </div>
    </div>

    {% if is_owner %}
        <div class="bottom-nav" id="bottomNav">
            <a class="nav-btn" href="/mxr">
                <img src="/mixlink/basic/images/mixlink-icon.svg" alt="Главная">
            </a>
            <a class="nav-btn active" href="/chats">
                <img src="/mixlink/basic/images/chat-logo.svg" alt="Чат">
            </a>
            <a class="nav-btn" href="/business/agent">
                <img src="/mixlink/basic/images/brain.svg" alt="Агент">
            </a>
            <a class="nav-btn">
                <img src="/mixlink/basic/images/calendar-logo.svg" alt="Календарь">
            </a>
            <a class="nav-btn" href="/business-profile">
                <img src="/mixlink/basic/images/settings-logo.svg" alt="Настройки">
            </a>
        </div>
    {% endif %}

{% endblock %}

{% block extra_js %}
    <script src="/mixlink/basic/js/buttom-nav.js"></script>
    <script>
        window.initialChats = {{ chats|tojson }};
        window.agentId = "{{ agent_id }}";
        console.log("initialChats:", window.initialChats);
    </script>
    <script type="module" src="/chat/js/chats.js"></script>
    <script type="module" src="/chat/js/socket.js"></script>
    <script type="module" src="/chat/js/manualResponse.js"></script>
    <script type="module" src="/chat/js/filter.js"></script>
    <script type="module" src="/chat/js/search.js"></script>
{% endblock %}

chats.js
import { iconMap } from '/chat/js/iconMap.js';
import { initMediaDOM, attachedFiles, openMediaModal, renderAttachedPreviews, uploadAttachments } from '/chat/js/media.js';
import { startTimer, stopTimer, enableManualMode } from '/chat/js/manualResponse.js';
import { socket } from '/chat/js/socket.js';
import { fileIcons } from '/chat/js/fileIcons.js';

// Автопредзагрузка аудио-иконок
;(() => {
    const basePath = '/mixlink/basic/images/';
    ['gray-play.svg','gray-pause.svg','white-play.svg','white-pause.svg']
        .forEach(name => {
            const img = new Image();
            img.src = basePath + name;
        });
})();

const mainChatList = document.getElementById('main-chat-list');
const chatDialog = document.getElementById('chat-dialog');
const chatMessages = document.getElementById('chat-messages');
const messageInput = document.getElementById('message-input');
const sendButton = document.querySelector('.send-button');
const backButton = document.getElementById('backButton');
const filterWrapper = document.querySelector('.filter-wrapper');
const searchContainer = document.querySelector('.search-container');
const searchOverlay = document.getElementById('search-overlay');
const chatTitle = document.getElementById('chat-title');
const dialogAvatar = document.getElementById('dialog-avatar');
const socialIcon = document.getElementById('social-icon');
const manualResponseTimer = document.getElementById('manual-response-timer');
const timerCountdown = document.getElementById('timer-countdown');
const manualResponseBtn = document.getElementById('manual-response-btn');
const chatInputContainer = document.querySelector('.chat-input-container');
const toggleContainer = document.querySelector('.ai-toggle-container');
const bottomNav = document.getElementById('bottomNav')

export let currentChatId = null;
export let chatsData = window.initialChats || [];
export const agentId = window.agentId;
let currentChatService = null;
let currentCustomerAvatar = null;
let currentAudio = null;
let currentImgElem  = null;
let isSending = false;
let _socialFilter = "all";


export function getSocialFilter() {
    return _socialFilter;
}

export function setSocialFilter(val) {
    _socialFilter = val;
}

export function renderChats() {
    mainChatList.innerHTML = "";

    // Отфильтруем chatsData по socialFilter
    const filtered = chatsData.filter(chat => {
        const filter = getSocialFilter();
        switch (filter) {
            case "whatsapp": return chat.service === "whatsapp_business_account";
            case "instagram": return chat.service === "instagram";
            case "telegram": return chat.service === "telegram";
            default: return true;
        }
    });

    // рендерим отфильтрованный массив
    filtered.forEach(chat => {
        const lastMsg = chat.last_message || "Нет сообщений";
        const lastTime = chat.last_time ? new Date(chat.last_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : "";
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
        mainChatList.appendChild(el);
    });
}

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

// Открытие чата
function openChat() {
    mainChatList.classList.add('hidden');
    chatDialog.classList.remove('hidden');
    bottomNav.classList.add('hidden');
    filterWrapper.classList.add('hidden');
    searchContainer.classList.add('hidden');
    searchOverlay.classList.add('hidden');
}

// Кнопка назад в список всех чатов
async function backToChatList() {
    mainChatList.classList.remove('hidden');
    chatDialog.classList.add('hidden');
    filterWrapper.classList.remove('hidden');
    searchContainer.classList.remove('hidden');
    bottomNav.classList.remove('hidden');
    chatMessages.innerHTML = '';
    await fetchChats();
}

export function appendMessage(message, role, created_at = null) {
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
                
                // --- Картинки ---
                if (attachment.type === 'image') {
                    hasImage = true;
                    wrapper.classList.add("image");
                    mediaEl = document.createElement("img");
                    mediaEl.src = attachment.url;
                    mediaEl.className = "message-image";
                    mediaEl.onclick = () => openMediaModal([{ type: "image", url: attachment.url }], 0);

                // --- Видео ---
                } else if (attachment.type === 'video') {
                    mediaEl = document.createElement("video");
                    mediaEl.src = attachment.url;
                    mediaEl.className = "message-video";
                    mediaEl.controls = true;

                // --- Аудио ---
                } else if (attachment.type === 'audio' || (typeof attachment === 'string' && ['mp3', 'ogg', 'wav', 'm4a'].includes(attachment.split('.').pop().toLowerCase()))) {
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

                    // Сразу сохраняем в дата-атрибутах иконки для этой кнопки:
                    const playButton = mediaEl.querySelector('.play-button');
                    const img = playButton.querySelector('img');
                    playButton.dataset.playIcon  = playIcon;
                    playButton.dataset.pauseIcon = pauseIcon;

                    let audio = null;
                    let isPlaying = false;

                    // Обработчик для кнопки воспроизведения
                    playButton.addEventListener('click', () => {
                        // Если был старый плеер — останавливаем и возвращаем его свою Play-иконку
                        if (currentAudio && currentAudio !== audio) {
                            currentAudio.pause();
                            if (currentImgElem) {
                                // const oldPlay = currentImgElem.dataset.playIcon;
                                const oldPlay = currentImgElem.closest('button').dataset.playIcon;
                                currentImgElem.src = `/mixlink/basic/images/${oldPlay}`;
                                currentImgElem.closest('button').classList.remove('playing');
                            }
                        }

                        // Если свой аудио ещё не создан — создаём
                        if (!audio) {
                            audio = new Audio(audioUrl);
                            audio.addEventListener('ended', () => {
                                isPlaying = false;
                                img.src = `/mixlink/basic/images/${playButton.dataset.playIcon}`;
                                playButton.classList.remove('playing');
                            });
                        }
                        if (isPlaying) {
                            audio.pause();
                            img.src = `/mixlink/basic/images/${playButton.dataset.playIcon}`;
                            playButton.classList.remove('playing');
                            isPlaying = false;

                            // сбрасываем иконку
                            currentAudio = null;
                            currentImgElem = null;
                        } else {
                            audio.play();
                            img.src = `/mixlink/basic/images/${playButton.dataset.pauseIcon}`;
                            playButton.classList.add('playing');
                            isPlaying = true;

                            // сохраняем как «текущий»
                            currentAudio = audio;
                            currentImgElem = img;
                        }
                    });
                    contentDiv.appendChild(mediaEl);

                } else {
                    mediaEl = document.createElement("div");
                    mediaEl.className = "file-block";
                    mediaEl.style.display = "flex";
                    mediaEl.style.alignItems = "center";
                    mediaEl.style.cursor = "pointer";
                    mediaEl.style.padding = "10px";
                    mediaEl.style.backgroundColor = "#1C1C1C";
                    mediaEl.style.borderRadius = "5px";
                    mediaEl.onclick = () => window.open(attachment.url, "_blank");

                    // Выбираем иконку по расширению
                    const ext = attachment.url.split('.').pop().toLowerCase();
                    const icon = document.createElement("img");
                    icon.src = fileIcons[ext] || fileIcons.default;
                    icon.style.width = "30px";
                    icon.style.height = "30px";
                    icon.style.marginRight = "10px";

                    // Название файла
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

    const frag = document.createDocumentFragment();
    frag.appendChild(wrapper);
    chatMessages.appendChild(frag);

    wrapper.scrollIntoView({ behavior: "smooth" });
}

// Переход в чат и загрузка истории
export async function navigateToChat(customerId, customerName, customerAvatar, service) {
    currentChatId = customerId;
    currentChatService = service;
    currentCustomerAvatar = customerAvatar;
    openChat();
    chatMessages.innerHTML = "";
    chatTitle.textContent = customerName;
    dialogAvatar.src = customerAvatar;

    if (iconMap[service]) {
        socialIcon.src = iconMap[service];
        socialIcon.style.display = 'block';
    } else {
        socialIcon.src = '';
        socialIcon.style.display = 'none';
    }

    // Снимаем статус "Непрочитано"
    const chatItem = document.querySelector(`.chat-item[data-customer-id="${customerId}"]`);
    if (chatItem) chatItem.classList.remove("unread");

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
                    manualResponseTimer.classList.remove('hidden');
                    manualResponseBtn.classList.add('hidden');
                    startTimer(expiresAt, chatInputContainer, manualResponseBtn, manualResponseTimer, timerCountdown);
                } else {
                    chatInputContainer.classList.add('hidden');
                    toggleContainer.classList.remove('hidden');
                    manualResponseTimer.classList.add('hidden');
                    manualResponseBtn.classList.remove('hidden');
                }
            } else {
                    chatInputContainer.classList.remove('hidden');
                    toggleContainer.classList.add('hidden');
                    manualResponseTimer.classList.remove('hidden');
                    manualResponseBtn.classList.add('hidden');
                    timerCountdown.textContent = "навсегда";
                    // if (timerInterval) {
                    //     clearInterval(timerInterval);
                    //     timerInterval = null;
                    // }
                    stopTimer();
                }
        } else {
            chatInputContainer.classList.add('hidden');
            toggleContainer.classList.remove('hidden');
            manualResponseTimer.classList.add('hidden');
            manualResponseBtn.classList.remove('hidden');
        }
    } catch (err) {
        console.error("Ошибка загрузки истории:", err);
        showNotification("Не удалось загрузить файлы");
        chatInputContainer.classList.add('hidden');
        manualResponseBtn.classList.remove('hidden');
        manualResponseTimer.classList.add('hidden');
        toggleContainer.classList.remove('hidden');
        throw err;
    }
    enableManualMode(currentChatId, agentId);
}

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
    initMediaDOM(sendMessage);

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
});

