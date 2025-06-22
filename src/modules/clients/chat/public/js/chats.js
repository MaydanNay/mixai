let currentChatId = null;
let currentChatService = null;
let timerInterval = null;

// Функция запуска таймера
function startTimer(expiresAt, chatInputContainer, manualResponseBtn, timerDiv, timerCountdown) {
    if (timerInterval) clearInterval(timerInterval);
    
    const updateTimer = () => {
        const now = new Date();
        const timeLeft = expiresAt - now;
        if (timeLeft <= 0) {
            clearInterval(timerInterval);
            timerCountdown.textContent = "0:00";
            chatInputContainer.style.display = "none";
            manualResponseBtn.style.display = "block";
            timerDiv.style.display = "none";
        } else {
            const minutes = Math.floor(timeLeft / 60000);
            const seconds = Math.floor((timeLeft % 60000) / 1000);
            timerCountdown.textContent = `${minutes}:${seconds < 10 ? '0' : ''}${seconds}`;
        }
    };
    updateTimer();
    timerInterval = setInterval(updateTimer, 1000);
}

// Переход в чат и загрузка истории
async function navigateToChat(customerId, customerName, customerAvatar, service) {
    currentChatId = customerId;
    currentChatService = service;
    
    const listEl = document.getElementById("main-chat-list");
    const dialog = document.getElementById("chat-dialog");
    const container = document.getElementById("chat-messages");

    container.innerHTML = "";
    listEl.style.display = "none";
    dialog.style.display = "flex";
    document.getElementById("chat-title").textContent = customerName;
    document.getElementById("dialog-avatar").src = customerAvatar;

    try {
        const resp = await fetch(`/${customerId}/messages?agent_id=${agentId}`);
        if (!resp.ok) throw new Error();
        const data = await resp.json();
        
        data.history.forEach(msg => {
            const wrapper = document.createElement("div");
            wrapper.className = `chat-message ${msg.role}`;

            if (msg.message.image_response) {
                wrapper.classList.add("image");

                const imgContainer = document.createElement("div");
                imgContainer.className = "image-time-container"; 

                const img = document.createElement("img");
                img.src = msg.message.image_response;
                img.className = "message-image";
                img.onclick = () => openMediaModal([ { type: "image", url: msg.message.image_response } ], 0);
                
                const timeSpan = document.createElement("span");
                timeSpan.className = "message-time";
                timeSpan.textContent = new Date(msg.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

                imgContainer.appendChild(img);
                imgContainer.appendChild(timeSpan);
                wrapper.appendChild(imgContainer);
            } else {
                const textSpan = document.createElement("span");
                textSpan.className = "message-text";
                textSpan.textContent = msg.message.text_response;
                wrapper.appendChild(textSpan);

                const timeSpan = document.createElement("span");
                timeSpan.className = "message-time";
                timeSpan.textContent = new Date(msg.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
                wrapper.appendChild(timeSpan);
            }
            container.appendChild(wrapper);
        });
        container.scrollTop = container.scrollHeight;
        
        // Управление видимостью chat-input-container и кнопки
        const chatInputContainer = document.querySelector(".chat-input-container");
        const manualResponseBtn = document.getElementById("manual-response-btn");
        const timerDiv = document.getElementById("manual-response-timer");
        const timerCountdown = document.getElementById("timer-countdown");

        // Управление видимостью
        if (data.manual_response && data.expires_at) {
            const expiresAt = new Date(data.expires_at * 1000);
            if (isNaN(expiresAt.getTime())) {
                console.error("Некорректный формат expires_at:", data.expires_at);
                showNotification("Ошибка: неверное время истечения.");
                return;
            }
            const now = new Date();
            if (expiresAt > now) {
                chatInputContainer.style.display = "flex";
                manualResponseBtn.style.display = "none";
                timerDiv.style.display = "block";
                startTimer(expiresAt, chatInputContainer, manualResponseBtn, timerDiv, timerCountdown);
            } else {
                chatInputContainer.style.display = "none";
                manualResponseBtn.style.display = "block";
                timerDiv.style.display = "none";
            }
        } else {
            chatInputContainer.style.display = "none";
            manualResponseBtn.style.display = "block";
            timerDiv.style.display = "none";
        }
    } catch (err) {
        console.error("Ошибка загрузки истории:", err);
    }
}

// Возврат к списку чатов
function backToChatList() {
    document.getElementById("chat-dialog").style.display = "none";
    document.getElementById("main-chat-list").style.display = "block";
}

// Авто‑рост textarea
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
        const blob = await fetch(file.url).then(res => res.blob()); // Преобразуем Data URL в Blob

        formData.append("file", blob, `file-${Date.now()}`);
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

let isSending = false;

// Отправка сообщения с текстом и файлами
async function sendMessage() {
    if (isSending) {
        console.log("Отправка уже в процессе, пропускаем");
        return
    };
    isSending = true;
    try {
        const inp = document.getElementById("message-input");
        const text = inp.value.trim();
        if (!text && attachedFiles.length === 0) {
            isSending = false;
            return;
        }
        console.log("[sendMessage] Отправка сообщения...");

        // Загружаем файлы и получаем их URL
        let attachmentUrls = [];
        if (attachedFiles.length > 0) {
            attachmentUrls = await uploadAttachments(attachedFiles);
        }
        console.log("Uploaded URLs:", attachmentUrls);

        // Отправляем сообщение через WebSocket
        socket.send(JSON.stringify({
            customer_id: currentChatId,
            message: {
                text_response: text,
                image_response: attachmentUrls.length > 0 ? attachmentUrls[0] : null
            }
        }));
        inp.value = "";
        resetInputHeight(inp);
        attachedFiles = [];
        renderAttachedPreviews();
    } catch (err) {
        console.error("Ошибка при отправке сообщения:", err);
    } finally {
        isSending = false;
    }
}

// Обработчик Enter для отправки
document.getElementById("message-input").addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
});

// Ресайз при вводе
document.getElementById("message-input").addEventListener("input", e => {
    resizeInput(e.target);
});

// Работа с прикреплёнными файлами
let attachedFiles = [];

document.addEventListener("DOMContentLoaded", () => {
    document.querySelector(".attach-button").addEventListener("click", () => {
        const inp = document.createElement("input");
        inp.type = "file";
        inp.accept = "image/*,video/*";
        inp.multiple = false;
        inp.onchange = ev => {
            const file = ev.target.files[0];
            if (!file) return;
            if (attachedFiles.length >= 10) {
                showNotification("Нельзя прикрепить больше 10 файлов!");
                return;
            }
            const reader = new FileReader();
            reader.onload = () => {
                attachedFiles.push({ type: file.type, url: reader.result });
                renderAttachedPreviews();
            };
            reader.readAsDataURL(file);
        };
        inp.click();
    });

    // Send button
    document.querySelector(".send-button").addEventListener("click", sendMessage);
});

// Превью прикреплённых файлов
function renderAttachedPreviews() {
    const container = document.getElementById("attached-media-container");
    container.innerHTML = "";
    attachedFiles.forEach((f, i) => {
        const wr = document.createElement("div");
        wr.style.position = "relative";
        const isImg = f.type.startsWith("image");
        const el = document.createElement(isImg ? "img" : "video");
        el.src = f.url;
        el.style.maxWidth = "50px";
        el.style.maxHeight = "50px";
        el.style.borderRadius = "10px";
        if (!isImg) el.controls = true;
        el.style.cursor = "pointer";
        el.onclick = () => openMediaModal(attachedFiles, i);

        const btn = document.createElement("button");
        btn.textContent = "×";
        btn.classList.add("close-btn");
        Object.assign(btn.style, {
            position:"absolute", top:"-5px", right:"-5px",
            background:"rgba(0,0,0,0.6)", color:"#fff",
            border:"none", cursor:"pointer",
            borderRadius:"50%", width:"20px", height:"20px"
        });
        btn.onclick = () => {
            attachedFiles = attachedFiles.filter((_, idx) => idx !== i);
            renderAttachedPreviews();
        };
        wr.appendChild(el);
        wr.appendChild(btn);
        container.appendChild(wr);
    });
}

// Галерея модального просмотра
function openMediaModal(gallery, currentIndex) {
    let modal = document.getElementById("media-modal");
    if (!modal) {
        modal = document.createElement("div");
        modal.id = "media-modal";
        Object.assign(modal.style, {
            position:"fixed", top:0, left:0,
            width:"100%", height:"100%",
            backgroundColor:"rgba(0,0,0,0.8)",
            display:"flex", alignItems:"center", justifyContent:"center",
            zIndex:10000
        });
        modal.onclick = () => modal.style.display = "none";
        document.body.appendChild(modal);
    }
    modal.innerHTML = "";
    modal.style.display = "flex";

    const mediaContainer = document.createElement("div");
    mediaContainer.style.position = "relative";

    const fileData = gallery[currentIndex];
    let mediaEl;
    if (fileData.type.startsWith("image")) {
        mediaEl = document.createElement("img");
        mediaEl.src = fileData.url;
        mediaEl.style.maxWidth = "80%";
        mediaEl.style.maxHeight = "80%";
    } else {
        mediaEl = document.createElement("video");
        mediaEl.src = fileData.url;
        mediaEl.controls = true;
        mediaEl.style.maxWidth = "90%";
        mediaEl.style.maxHeight = "90%";
    }
    mediaContainer.appendChild(mediaEl);
    modal.appendChild(mediaContainer);

    if (gallery.length > 1) {
        const nav = (dir) => {
            let idx = currentIndex + dir;
            if (idx < 0) idx = gallery.length - 1;
            if (idx >= gallery.length) idx = 0;
            openMediaModal(gallery, idx);
        };
        const left = document.createElement("button");
        left.textContent = "<";
        Object.assign(left.style, { position:"absolute", left:"10px", top:"50%", fontSize:"2em", background:"none", border:"none", color:"#fff", cursor:"pointer" });
        left.onclick = e => { e.stopPropagation(); nav(-1); };
        const right = document.createElement("button");
        right.textContent = ">";
        Object.assign(right.style, { position:"absolute", right:"10px", top:"50%", fontSize:"2em", background:"none", border:"none", color:"#fff", cursor:"pointer" });
        right.onclick = e => { e.stopPropagation(); nav(1); };
        modal.appendChild(left);
        modal.appendChild(right);
    }
    mediaContainer.onclick = e => e.stopPropagation();
};

document.getElementById("manual-response-btn").addEventListener("click", async () => {
    if (!currentChatId) {
        console.log("currentChatId не установлен, выход");
        return;
    }

    // Обновляем интерфейс
    const chatInputContainer = document.querySelector(".chat-input-container");
    console.log("chatInputContainer:", chatInputContainer);
    if (!chatInputContainer) {
        console.error("Элемент chat-input-container не найден");
        return;
    }
    
    const manualResponseBtn = document.getElementById("manual-response-btn");
    const timerDiv = document.getElementById("manual-response-timer");
    const timerCountdown = document.getElementById("timer-countdown");

    try {
        const resp = await fetch(`/api/set_manual_response`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ customer_id: currentChatId, agent_id: agentId })
        });
        if (resp.ok) {
            const data = await resp.json();
            console.log("Ответ сервера:", data);
            showNotification("Режим ручного ответа активирован");

            chatInputContainer.style.display = "flex";
            manualResponseBtn.style.display = "none";
            timerDiv.style.display = "block";

            const expiresAt = new Date(data.expires_at * 1000);
            console.log("Запускаем таймер до:", expiresAt);
            startTimer(expiresAt, chatInputContainer, manualResponseBtn, timerDiv, timerCountdown);
        } else {
            console.error("Ошибка сервера:", resp.status);
            showNotification("Ошибка при активации ручного ответа.");
        }
    } catch (err) {
        console.error("Ошибка при запросе:", err);
        showNotification("Не удалось выполнить запрос к серверу.");
    }
});

let socket;

function appendMessage(message, role) {
    console.log(`[appendMessage] role=${role}, message=${JSON.stringify(message)}`);
    const container = document.getElementById("chat-messages");
    if (!container) {
        console.error("Контейнер chat-messages не найден");
        return;
    }
    const wrapper = document.createElement("div");
    wrapper.className = `chat-message ${role}`;

    // // Добавляем текст, если есть
    // if (message.text_response) {
    //     const textSpan = document.createElement("span");
    //     textSpan.className = "message-text";
    //     textSpan.textContent = message.text_response;
    //     wrapper.appendChild(textSpan);
    // }

    // // Добавляем изображение, если есть
    // if (message.image_response) {
    //     const img = document.createElement("img");
    //     img.src = message.image_response;
    //     img.className = "message-img";
    //     img.style.maxWidth = "200px";
    //     wrapper.appendChild(img);
    // }

    if (message.image_response) {
        wrapper.classList.add("image");
        const imgContainer = document.createElement("div");
        imgContainer.className = "image-time-container";
        const img = document.createElement("img");
        img.src = message.image_response;
        img.className = "message-image";
        img.onclick = () => openMediaModal([{ type: "image", url: message.image_response }], 0);
        const timeSpan = document.createElement("span");
        timeSpan.className = "message-time";
        timeSpan.textContent = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        imgContainer.appendChild(img);
        imgContainer.appendChild(timeSpan);
        wrapper.appendChild(imgContainer);
    } else if (message.text_response) {
        const textSpan = document.createElement("span");
        textSpan.className = "message-text";
        textSpan.textContent = message.text_response;
        wrapper.appendChild(textSpan);
        const timeSpan = document.createElement("span");
        timeSpan.className = "message-time";
        timeSpan.textContent = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        wrapper.appendChild(timeSpan);
    }

    // // Добавляем время
    // const timeSpan = document.createElement("span");
    // timeSpan.className = "message-time";
    // timeSpan.textContent = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    // wrapper.appendChild(timeSpan);

    container.appendChild(wrapper);
    // container.scrollTop = container.scrollHeight;
    wrapper.scrollIntoView({ behavior: "smooth" });
}

document.addEventListener("DOMContentLoaded", () => {
    socket = new WebSocket(
        (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/business'
    );
    socket.onopen = () => console.log("WebSocket для бизнеса открыт");
    socket.onmessage = (event) => {
        console.log("Необработанное сообщение:", event.data);
        let msg;
        try {
            msg = JSON.parse(event.data);
            if (msg.type === "new_message") {
                if (String(msg.customer_id) === String(currentChatId)) {
                    appendMessage(msg.message, "customer");
                } else {
                    showNotification(`Поступило новое сообщение от ${msg.customer_name}`);
                    const chatItem = document.querySelector(`.chat-item[data-customer-id="${msg.customer_id}"]`);
                    if (chatItem) chatItem.classList.add("new-message");
                }
            } else if (msg.type === "sent_message" && msg.customer_id === currentChatId) {
                appendMessage(msg.message, "business");
            } else if (msg.type === "ai_response" && msg.customer_id === currentChatId) {
                appendMessage(msg.message, "assistant");
            }
        } catch (e) {
            console.error("Некорректный формат сообщения WebSocket:", event.data);
            return;
        }
    };
    socket.onclose = () => {
        console.log("WebSocket закрыт, переподключаемся...");
        setTimeout(() => {
            socket = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/business');
        }, 1000);
    }
    socket.onerror = (err) => console.error("Ошибка WebSocket:", err);
});

window.addEventListener("beforeunload", () => socket.close());
