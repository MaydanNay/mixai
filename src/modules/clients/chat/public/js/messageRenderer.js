import { openMediaModal } from '/chat/js/media.js';
import { fileIcons } from '/chat/js/fileIcons.js';

const chatMessages = document.getElementById('chat-messages');
let currentAudio = null, currentImgElem = null;

// Функция для отрисовки и вставки одного сообщения в чат
export function appendMessage(message, role, created_at = null) {
    const wrapper = document.createElement("div");
    wrapper.className = `chat-message ${role}`;
    wrapper.__msg = message;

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

    // // 2) Лонг‑пресс на мобилке
    // let pressTimer;
    // wrapper.addEventListener('touchstart', e => {
    //     pressTimer = setTimeout(() => {
    //         const touch = e.touches[0];
    //         showContextMenu(touch.pageX, touch.pageY, wrapper, message);
    //     }, 600);
    // });
    // ['touchend','touchmove','touchcancel'].forEach(evt =>
    //     wrapper.addEventListener(evt, () => clearTimeout(pressTimer))
    // );

    chatMessages.appendChild(frag);
    wrapper.scrollIntoView({ behavior: "smooth" });
}
