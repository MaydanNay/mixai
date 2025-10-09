// src/modules/clients/chat/public/js/messageRenderer.js

import { openMediaModal } from '/chat/js/media.js';
import { fileIcons } from '/chat/js/fileIcons.js';

let currentAudio = null;
let currentImgElem = null;
let chatMessages = null;

function getChatMessagesEl() {
    if (!chatMessages || !document.contains(chatMessages)) {
        chatMessages = document.getElementById('chat-messages');
    }
    return chatMessages;
}

function inferTypeFromUrl(url = '') {
    const ext = (url || '').split('.').pop().toLowerCase();
    if (['jpg','jpeg','png','gif','webp'].includes(ext)) return 'image';
    if (['mp4','webm','mov','3gp'].includes(ext)) return 'video';
    if (['mp3','wav','ogg','m4a'].includes(ext)) return 'audio';
    return 'file';
}

function normalizeAttachment(a) {
    if (!a) return null;
    if (typeof a === 'string') {
        const ext = a.split('.').pop().toLowerCase();
        if (['jpg','jpeg','png','gif','webp'].includes(ext)) return { type: 'image', url: a };
        if (['mp4','webm','mov','3gp'].includes(ext)) return { type: 'video', url: a };
        if (['mp3','wav','ogg','m4a'].includes(ext)) return { type: 'audio', url: a };
        return { type: 'file', url: a, name: a.split('/').pop() };
    }
    return { type: a.type || inferTypeFromUrl(a.url), url: a.url, name: a.name };
}

export function isNearBottom(el, threshold = 120) {
    return (el.scrollHeight - el.clientHeight - el.scrollTop) < threshold;
}


function escapeHtml(s='') {
    return String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
}

const PIN_STORAGE_PREFIX = 'mixnet_pinned_tools:';

// получить список закрепленных инструментов для project
export function getPinnedToolsForProject(projectId = 'global') {
    try {
        const raw = localStorage.getItem(PIN_STORAGE_PREFIX + projectId);
        return raw ? JSON.parse(raw) : [];
    } catch(e) { 
        return []; 
    }
}
export function savePinnedToolsForProject(projectId = 'global', arr = []) {
    try { localStorage.setItem(PIN_STORAGE_PREFIX + projectId, JSON.stringify(arr)); } catch(e){ console.warn(e); }
}

// helper: форматирование метки времени в "20:00 06.10.2025г."
function formatTimestampToHuman(ts) {
    try {
        const d = new Date(ts);
        if (isNaN(d)) return '';
        const pad = (n) => String(n).padStart(2, '0');
        const hh = pad(d.getHours());
        const mm = pad(d.getMinutes());
        const dd = pad(d.getDate());
        const mmth = pad(d.getMonth() + 1);
        const yyyy = d.getFullYear();
        return `${hh}:${mm} ${dd}.${mmth}.${yyyy} г.`;
    } catch (e) {
        return '';
    }
}

// отрисовать список закреплённых в правой колонке
export function renderPinnedToolsList(projectId = '') {
    try {
        const right = document.getElementById('projectBody') || document.querySelector('#chatModal .panel .right');
        if (!right) return;

        // Очистка старого
        let list = right.querySelector('.pinned-tools-list');
        if (list) list.remove();

        const arr = getPinnedToolsForProject(projectId);
        if (!arr.length) return;

        list = document.createElement('div');
        list.className = 'pinned-tools-list';
        arr.forEach(tool => {
            const el = document.createElement('div');
            el.className = 'pinned-tool';
            el.setAttribute('data-pinned-key', tool.id || (tool.tool + '|' + (tool.title||'')).replace(/\s+/g,'_'));
           
            const tsSource = tool.created_at || tool._pinned_at || new Date().toISOString();
            const humanTime = formatTimestampToHuman(tsSource);
            const typeText = (tool.type || tool.tool || '').toString();

            el.innerHTML = `
                <div class="pt-left">
                    <img src="${tool.icon || '/project/images/mix-tool.webp'}" class="pt-icon" alt="">
                    <div class="pt-type" style="font-size:12px; color:var(--muted);">${escapeHtml(typeText)}</div>
                </div>
                <div style="flex:1; min-width:0">
                    <div class="pt-title">${escapeHtml(tool.title || tool.tool)}</div>
                    <div class="pt-time" style="font-size:12px; color:var(--muted); white-space:nowrap;">${escapeHtml(humanTime)}</div>
                    <div class="pt-text">${escapeHtml(tool.text || '')}</div>
                </div>
                <button class="pt-remove" title="Удалить">✕</button>
            `;

            el.querySelector('.pt-remove').addEventListener('click', () => {
                const newArr = getPinnedToolsForProject(projectId).filter(t => (t.id || (t.tool + '|' + (t.title||''))) !== (tool.id || tool.tool));
                savePinnedToolsForProject(projectId, newArr);
                renderPinnedToolsList(projectId);
            });
            list.appendChild(el);
        });
        right.appendChild(list);
    } catch(e) { 
        console.warn('renderPinnedToolsList failed', e); 
    }
}

// helper: удаляет связанные тул-блоки
export function removeRelatedToolBlocksById(relatedId) {
    try {
        if (!relatedId) return;
        const nodes = Array.from(document.querySelectorAll(`.tool-block[data-related-id="${relatedId}"]`));
        nodes.forEach(n => n.remove());
    } catch(e) {  
        console.warn('removeRelatedToolBlocksById', e); 
    }
}

// рендерит тулблок под сообщением
export function renderToolBlockUnderMessage(msgEl, tools = [], projectId = 'global', options = {}) {
    try {
        if (!tools || !tools.length || !msgEl) return;
        const { autoPin = false, temp = false } = options;

        // determine related id (prefer idempotency / server id)
        const relatedId = (msgEl.getAttribute && (msgEl.getAttribute('data-idempotency') || msgEl.getAttribute('data-server-id'))) || (msgEl.__msg && (msgEl.__msg.idempotency_key || msgEl.__msg.id)) || null;

        // если уже есть тул-блоки для этого relatedId - удалим
        if (relatedId) removeRelatedToolBlocksById(relatedId);

        const tb = document.createElement('div');
        tb.className = 'tool-block';
        if (relatedId) tb.setAttribute('data-related-id', relatedId);
        if (temp) tb.classList.add('temp-tool');

        let didAutoPin = false;
        tools.forEach(tool => {
            const c = document.createElement('div');
            c.className = 'tool-card-inline';

            const tsSource = tool.created_at || tool._pinned_at || new Date().toISOString();
            const humanTime = formatTimestampToHuman(tsSource);
            const typeText = (tool.type || tool.tool || '').toString();

            c.innerHTML = `
                <div class="tool-left">
                    <img src="${tool.icon || '/project/images/mix-tool.webp'}" class="tool-icon-small" alt="">
                    <div class="tool-type" style="font-size:12px; color:var(--muted);">${escapeHtml(typeText)}</div>
                </div>
                <div class="tool-body">
                    <div class="tool-title">${escapeHtml(tool.title || tool.tool || 'Tool')}</div>
                    <div class="tool-time" style="font-size:12px; color:var(--muted); white-space:nowrap;">${escapeHtml(humanTime)}</div>
                    <div class="tool-text">${escapeHtml(tool.text || '')}</div>
                </div>
            `;
            tb.appendChild(c);

            // Автодобавление в правую часть
            if (autoPin || tool.auto_pin) {
                try { 
                    pinToolToRight(tool, projectId); didAutoPin = true; 
                } catch(e) { 
                    console.warn('auto pin failed', e); 
                }
            }
        });

        // вставляем после сообщения
        if (msgEl.parentNode) {
            try {
                if (msgEl.nextSibling) {
                    msgEl.parentNode.insertBefore(tb, msgEl.nextSibling);
                } else {
                    msgEl.parentNode.appendChild(tb);
                }
            } catch(e) {
                const container = document.getElementById('chat-messages') || document.querySelector('#chatModal .panel .left .chat-messages');
                if (container) container.appendChild(tb);
            }
        } else {
            const container = document.getElementById('chat-messages') || document.querySelector('#chatModal .panel .left .chat-messages');
            if (container) container.appendChild(tb);
        }

        // если автозакрепление произошло - обновим правую панель
        if (didAutoPin) {
            try { 
                renderPinnedToolsList(projectId); 
            } catch(e) { 
                console.warn('renderPinnedToolsList after autopin failed', e); 
            }
        }
        return tb;
    } catch(e) { 
        console.warn('renderToolBlockUnderMessage failed', e); 
    }
}


// pin в localStorage
export function pinToolToRight(tool = {}, projectId = 'global') {
    try {
        if (!tool) return;
        const arr = getPinnedToolsForProject(projectId);
        const key = tool.id || (tool.tool + '|' + (tool.title||'')).replace(/\s+/g,'_');
        if (arr.some(t => (t.id || (t.tool + '|' + (t.title||''))) === (tool.id || (tool.tool + '|' + (tool.title||''))))) return;
        arr.unshift(tool);
        savePinnedToolsForProject(projectId, arr.slice(0, 30)); // лимит 30
    } catch(e) { 
        console.warn('pinToolToRight failed', e); 
    }
}


// helper: determine whether assistant payload is empty (no text, no attachments, no tools)
export function isEmptyAssistantMessage(msg) {
    const text = String((msg && (msg.text_response ?? msg.text)) || '').trim();
    const attachments = Array.isArray(msg.attachments) ? msg.attachments : [];
    const tools = Array.isArray(msg.tools) ? msg.tools : [];
    return !text && attachments.length === 0 && tools.length === 0;
}

// Функция для отрисовки и вставки одного сообщения в чат
export function appendMessage(message, role, created_at = Date.now(), __local = false, idempotencyKey = null) {
    if (!message || (typeof message !== 'object' && typeof message !== 'string')) {
        console.error('appendMessage called with invalid message:', message, 'role:', role, 'created_at:', created_at);
        return;
    }

    // если message передан как строка — приводим к объекту
    if (typeof message === 'string') message = { text_response: message };

    // guard: не добавляем пустые ответы ассистента
    const maybeText = String(message.text_response ?? message.text ?? '').trim();
    const atts = Array.isArray(message.attachments) ? message.attachments : [];
    const toolsArr = Array.isArray(message.tools) ? message.tools : [];
    if (role === 'assistant' && isEmptyAssistantMessage(message)) {
        console.info('appendMessage: skipping empty assistant message', message);
        return null;
    }

    // нормализованная галерея для этого сообщения
    const galleryArr = (message.attachments && Array.isArray(message.attachments)) 
        ? message.attachments.map(normalizeAttachment).filter(Boolean) : [];

    // --- попытка определить айди сообщения (idempotency / server id) для дедупа ---
    const _idempot = idempotencyKey || message?.idempotencyKey || message?.idempotency_key || message?.idempotency || null;
    const _serverId = message?.id || message?.message_id || message?.uuid || message?.server_id || null;

    // Если контейнер уже содержит элемент с таким idempotency или server id — не дублируем
    const container = getChatMessagesEl();
    if (container) {
        if (_idempot && container.querySelector(`.chat-message[data-idempotency="${_idempot}"]`)) {
            console.info('Skipping append — idempotency exists', _idempot);
            return;
        }
        if (_serverId && container.querySelector(`.chat-message[data-server-id="${_serverId}"]`)) {
            console.info('Skipping append — server id exists', _serverId);
            return;
        }
    }

    const wrapper = document.createElement("div");
    wrapper.className = `chat-message ${role}`;
    wrapper.__msg = message;
    if (_idempot) wrapper.setAttribute('data-idempotency', _idempot);
    if (_serverId) wrapper.setAttribute('data-server-id', _serverId);

    // --- локальный флаг: аргумент __local или поле в message ---
    const isLocal = !!(__local || message?.__local);
    if (isLocal) {
        wrapper.setAttribute('data-local', '1');
        wrapper.classList.add('local','pending');
    }

    // --- thread / project метки ---
    const threadId = message?.thread_id || message?.threadId || message?.thread || null;
    const projectId = message?.project_id || message?.projectId || message?.project || null;
    if (threadId) wrapper.setAttribute('data-thread-id', threadId);
    if (projectId) wrapper.setAttribute('data-project-id', projectId);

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
            } else if (typeof attachment === 'object' && (attachment.type === 'image' || inferTypeFromUrl(attachment.url) === 'image')) {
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

                    mediaEl.onclick = () => {
                        const idx = galleryArr.findIndex(it => it.url === (attachment.url || attachment));
                        openMediaModal(galleryArr, Math.max(0, idx));
                    };
                } else if (attachment.type === 'video') {
                    mediaEl = document.createElement("video");
                    mediaEl.src = attachment.url;
                    mediaEl.className = "message-video";
                    mediaEl.controls = true;
                } else if (attachment.type === 'audio' || (typeof attachment === 'string' && ['mp3', 'ogg', 'wav', 'm4a'].includes(attachment.split('.').pop().toLowerCase()))) {
                    const audioUrl = typeof attachment === 'object' ? attachment.url : attachment;
                    const sender = role;
                    const duration = '0:00'; // Пока статично, можно добавить логику для получения длительности
                    const time = created_at ? new Date(created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
                    const progress = 0; // Можно обновлять при воспроизведении

                    // Создаём контейнер для аудио
                    // mediaEl = document.createElement('div');
                    // mediaEl.className = `audio-message`;

                    // Выбираем иконку Play в зависимости от отправителя
                    const isUserSender = (sender === 'customer' || sender === 'user');
                    const playIcon = isUserSender ? 'gray-play.svg' : 'white-play.svg';
                    const pauseIcon = isUserSender ? 'gray-pause.svg' : 'white-pause.svg';

                    // Вставляем HTML-структуру, соответствующую audio.css
                    // mediaEl.innerHTML = `
                    //     <div class="audio-container">
                    //         <div class="audio-top">
                    //             <button class="play-button" data-audio="${audioUrl}">
                    //                 <img src="/mixlink/basic/images/${playIcon}" alt="Play">
                    //             </button>
                    //             <div class="waveform-container">
                    //                 <div class="waveform">
                    //                     <div class="waveform-progress" style="width: ${progress}%"></div>
                    //                 </div>
                    //                 <span class="audio-duration">${duration}</span>
                    //             </div>
                    //         </div>
                    //         <span class="message-time">${time}</span>
                    //     </div>
                    // `;
                    const outer = document.createElement('div');
                    outer.className = 'audio-message';

                    const audioContainer = document.createElement('div');
                    audioContainer.className = 'audio-container';

                    const audioTop = document.createElement('div');
                    audioTop.className = 'audio-top';

                    const playButton = document.createElement('button');
                    playButton.className = 'play-button';
                    playButton.setAttribute('data-audio', audioUrl);
                    playButton.setAttribute('type', 'button');

                    const imgEl = document.createElement('img');
                    imgEl.src = `/mixlink/basic/images/${playIcon}`;
                    imgEl.alt = 'Play';

                    playButton.appendChild(imgEl);
                    audioTop.appendChild(playButton);

                    const waveformContainer = document.createElement('div');
                    waveformContainer.className = 'waveform-container';
                    const waveform = document.createElement('div');
                    waveform.className = 'waveform';
                    const waveformProgress = document.createElement('div');
                    waveformProgress.className = 'waveform-progress';
                    waveformProgress.style.width = `${progress}%`;
                    waveform.appendChild(waveformProgress);
                    waveformContainer.appendChild(waveform);

                    const durationSpan = document.createElement('span');
                    durationSpan.className = 'audio-duration';
                    durationSpan.textContent = duration;
                    waveformContainer.appendChild(durationSpan);

                    audioTop.appendChild(waveformContainer);
                    audioContainer.appendChild(audioTop);

                    const timeSpanEl = document.createElement('span');
                    timeSpanEl.className = 'message-time';
                    timeSpanEl.textContent = time;
                    audioContainer.appendChild(timeSpanEl);

                    // сохранить иконки в дата-атрибутах
                    playButton.dataset.playIcon = playIcon;
                    playButton.dataset.pauseIcon = pauseIcon;

                    let audio = null;
                    let isPlaying = false;

                    // Обработчик для кнопки воспроизведения
                    playButton.addEventListener('click', () => {
                        if (currentAudio && currentAudio !== audio) {
                            try { currentAudio.pause(); } catch(e) {}
                            if (currentImgElem) {
                                const oldPlay = currentImgElem.closest('button').dataset.playIcon;
                                if (oldPlay) currentImgElem.src = `/mixlink/basic/images/${oldPlay}`;
                                currentImgElem.closest('button')?.classList.remove('playing');
                            }
                        }

                        // Если свой аудио ещё не создан - создаём
                        if (!audio) {
                            audio = new Audio(audioUrl);
                            audio.addEventListener('ended', () => {
                                isPlaying = false;
                                imgEl.src = `/mixlink/basic/images/${playButton.dataset.playIcon}`;
                                playButton.classList.remove('playing');
                            });
                        }
                        if (isPlaying) {
                            audio.pause();
                            imgEl.src = `/mixlink/basic/images/${playButton.dataset.playIcon}`;
                            playButton.classList.remove('playing');
                            isPlaying = false;
                            currentAudio = null;
                            currentImgElem = null;
                        } else {
                            audio.play();
                            imgEl.src = `/mixlink/basic/images/${playButton.dataset.pauseIcon}`;
                            playButton.classList.add('playing');
                            isPlaying = true;
                            currentAudio = audio;
                            currentImgElem = imgEl;
                        }
                    });
                    outer.appendChild(audioContainer);
                    mediaEl = outer;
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

                    // Выбираем иконку по расширению - используем сначала имя файла если есть
                    const nameForExt = attachment.name || attachment.url || '';
                    const ext = (nameForExt.split('.').pop() || '').toLowerCase().split('?')[0];
                    const icon = document.createElement("img");
                    icon.src = fileIcons[ext] || fileIcons.default;
                    icon.style.width = "30px";
                    icon.style.height = "30px";
                    icon.style.marginRight = "10px";

                    // Название файла - используем attachment.name если он есть
                    const fileName = document.createElement("span");
                    fileName.textContent = attachment.name || (attachment.url || '').split('/').pop();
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
                    mediaEl.onclick = () => {
                        const idx = galleryArr.findIndex(it => it.url === (attachment.url || attachment));
                        openMediaModal(galleryArr, Math.max(0, idx));
                    };
                } else if (['mp4', '3gp'].includes(ext)) {
                    mediaEl = document.createElement("video");
                    mediaEl.src = attachment;
                    mediaEl.className = "message-video";
                    mediaEl.controls = true;
                } else {
                    mediaEl = document.createElement("div");
                    mediaEl.className = "file-block";
                    mediaEl.style.display = "flex";
                    mediaEl.style.alignItems = "center";
                    mediaEl.style.cursor = "pointer";
                    mediaEl.style.padding = "10px";
                    mediaEl.style.backgroundColor = "#1C1C1C";
                    mediaEl.style.borderRadius = "5px";
                    mediaEl.onclick = () => window.open(attachment, "_blank");

                    const ext = (attachment.split('.').pop() || '').toLowerCase().split('?')[0];
                    const icon = document.createElement("img");
                    icon.src = fileIcons[ext] || fileIcons.default;
                    icon.style.width = "30px";
                    icon.style.height = "30px";
                    icon.style.marginRight = "10px";

                    const fileName = document.createElement("span");
                    fileName.textContent = (attachment.split('/').pop() || attachment).slice(0, 200);
                    fileName.style.color = "#fff";

                    mediaEl.appendChild(icon);
                    mediaEl.appendChild(fileName);
                }
            } else {
                console.error("Некорректный формат attachment:", attachment);
                return;
            }
            if (mediaEl instanceof Node) {
                contentDiv.appendChild(mediaEl);
            }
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
    // const container = getChatMessagesEl();
    if (!container) {
        console.warn('chat-messages element not found - skipping appendMessage');
        return;
    }
    
    // решаем автоскролл в момент вставки
    const shouldAutoScroll = isNearBottom(container);
    container.appendChild(frag);
    if (shouldAutoScroll) container.scrollTop = container.scrollHeight;

    //     // wrapper.scrollIntoView({ behavior: "smooth" });
    //     if (container) {
    //         requestAnimationFrame(() => {
    //             container.scrollTop = container.scrollHeight;
    //         });
    //     }

    // }

    // если есть изображения — подстраховка: после загрузки картинок ещё раз прокрутить
    const imgs = wrapper.querySelectorAll('img');
    if (imgs.length) {
        let loaded = 0;
        imgs.forEach(img => {
            if (img.complete) {
                loaded++;
            } else {
                img.addEventListener('load', () => {
                    loaded++;
                    if (loaded === imgs.length && shouldAutoScroll) container.scrollTop = container.scrollHeight;
                }, { once: true });
                img.addEventListener('error', () => {
                    loaded++;
                    if (loaded === imgs.length && shouldAutoScroll) container.scrollTop = container.scrollHeight;
                }, { once: true });
            }
        });
        if (loaded === imgs.length && shouldAutoScroll) container.scrollTop = container.scrollHeight;
    }
    return wrapper;
}