// function showSearchOverlay() {
//     const mainChatList = document.getElementById("main-chat-list");
//     const searchOverlay = document.getElementById("search-overlay");

//     if (mainChatList.style.display !== "none") {
//         mainChatList.style.display = "none";
//     }
//     searchOverlay.style.display = "flex";
// }

// function hideSearchOverlayIfEmpty() {
//     const searchInput = document.getElementById("search-input").value.trim();
//     const mainChatList = document.getElementById("main-chat-list");
//     const searchOverlay = document.getElementById("search-overlay");

//     if (!searchInput) {
//         if (searchOverlay.style.display !== "none") {
//             searchOverlay.style.display = "none";
//         }
//         mainChatList.style.display = "block";
//     }
// }

// function handleSearchInput() {
//     const searchInput = document.getElementById("search-input").value.toLowerCase();
//     const searchResults = document.getElementById("search-results");

//     // Очистить результаты поиска
//     searchResults.innerHTML = "";

//     // Фильтрация чатов
//     const filteredChats = chatsData.filter(
//         chat => chat.customer_name.toLowerCase().includes(searchInput)
//     );

//     // Если результаты есть
//     if (filteredChats.length > 0) {
//         filteredChats.forEach(chat => {
//             const chatItem = document.createElement("div");
//             chatItem.classList.add("chat-item");
//             chatItem.onclick = () => navigateToChat(chat.customer_id, chat.customer_name);
//             chatItem.innerHTML = `
//                 <img src="${chat.customer_avatar}" alt="Avatar" class="chat-avatar">
//                 <div class="chat-details">
//                     <p class="chat-name">${chat.customer_name}</p>
//                     <p class="chat-message">${chat.last_message || "Нет сообщений"}</p>
//                 </div>
//             `;
//             searchResults.appendChild(chatItem);
//         });
//     } else {
//         const noResults = document.createElement("p");
//         noResults.textContent = "Ничего не найдено";
//         noResults.classList.add("no-results");
//         searchResults.appendChild(noResults);
//     }
// }



// // ///////////////////////////////////////////////////////////////////////////////////////////////////////////////

// // Загрузка списка чатов из данных, переданных в шаблон
// function loadChats() {
//     const mainChatList = document.getElementById("main-chat-list");
//     mainChatList.innerHTML = "";

//     chatsData.forEach(chat => {
//         const lastMessage = chat.last_message || "Нет сообщений";
//         const lastTime = chat.last_time ? new Date(chat.last_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : "";

//         const chatItem = document.createElement("div");
//         chatItem.classList.add("chat-item");
//         chatItem.onclick = () => navigateToChat(chat.customer_id, chat.customer_name);
//         chatItem.innerHTML = `
//             <img src="${chat.customer_avatar}" alt="Avatar" class="chat-avatar">
//             <div class="chat-details">
//                 <p class="chat-name">${chat.customer_name}</p>
//                 <p class="chat-message">${lastMessage}</p>
//             </div>
//             <div class="chat-time">${lastTime}</div>
//         `;
//         mainChatList.appendChild(chatItem);
//     });
// }

// // Переход к чату и загрузка истории сообщений
// async function navigateToChat(customerId, customerName) {
//     // Скрыть список чатов
//     document.getElementById("main-chat-list").style.display = "none";

//     // Показать диалог
//     const chatDialog = document.getElementById("chat-dialog");
//     chatDialog.style.display = "flex";

//     // Обновить заголовок диалога
//     document.getElementById("chat-title").textContent = customerName;

//     // Загрузить историю сообщений
//     try {
//         const response = await fetch(`/${customerId}/messages?agent_id=${agentId}`);
//         if (!response.ok) throw new Error("Ошибка загрузки сообщений");
//         const data = await response.json();
//         const messages = data.history;

//         const chatMessages = document.getElementById("chat-messages");
//         chatMessages.innerHTML = ""; // Очистить текущие сообщения

//         messages.forEach(msg => {
//             const messageElement = document.createElement("div");
//             const messageTime = msg.created_at ? new Date(msg.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : "";

//             messageElement.className = `chat-message ${msg.role === "user" ? "user" : "assistant"}`;
//             messageElement.innerHTML = `
//                 <span class="message-text">${msg.content}</span>
//                 <span class="message-time">${messageTime}</span>
//             `;
//             chatMessages.appendChild(messageElement);
//         });

//         // Прокрутить к последнему сообщению
//         chatMessages.scrollTop = chatMessages.scrollHeight;
//     } catch (error) {
//         console.error("Ошибка при загрузке сообщений:", error);
//     }
// }

// // Возврат к списку чатов
// function backToChatList() {
//     document.getElementById("main-chat-list").style.display = "block";
//     document.getElementById("chat-dialog").style.display = "none";
// }

// // ///////////////////////////////////////////////////////////////////////////////////////////////////////////////

// /* Функция авто-увеличения textarea */
// function resizeInput(input) {
//     input.style.height = "auto";
//     input.style.height = input.scrollHeight + "px";
//     const maxHeight = 120;
//     if (input.scrollHeight > maxHeight) {
//         input.style.height = maxHeight + "px";
//         input.style.overflowY = "scroll";
//     } else {
//         input.style.overflowY = "hidden";
//     }
// }

// // Функция для сброса высоты поля ввода
// function resetInputHeight(input) {
//     input.style.height = "26px"; // Возвращаем начальную высоту
//     input.style.overflowY = "hidden"; // Отключаем прокрутку
// }

// // Обработчик нажатия клавиши Enter
// document.getElementById("message-input").addEventListener('keydown', (event) => {
//     if (event.key === 'Enter' && !event.shiftKey) { // Отправляем сообщение только по нажатию Enter
//         event.preventDefault(); // Предотвращаем стандартное поведение (перевод строки)
//         sendMessage(); // Отправляем сообщение
//     }
// });

// // Отслеживаем изменения в поле ввода
// const inputField = document.getElementById("message-input");
// inputField.addEventListener("input", function () {
//     resizeInput(inputField);
// });

// // // Обработчик для кнопки прикрепления
// // document.querySelector('.attach-button').addEventListener('click', () => {
// //     alert("Здесь будет функционал для прикрепления файлов.");
// // });

// // ===========================================================================================

// let attachedFiles = []; // Массив для хранения данных о прикреплённых файлах

// document.addEventListener("DOMContentLoaded", function () {
//     const attachButton = document.querySelector(".attach-button");
//     const attachedMediaContainer = document.getElementById("attached-media-container");
//     const messageInput = document.getElementById("message-input");
//     const sendBtn = document.querySelector(".send-button");

//     // Отправка сообщения по нажатию Enter (без Shift)
//     messageInput.addEventListener("keydown", function (e) {
//         if (e.key === "Enter" && !e.shiftKey) {
//             e.preventDefault();
//             sendMessage();
//         }
//     });

//     // Обработчик кнопки «Прикрепить»
//     attachButton.addEventListener("click", function () {
//         const input = document.createElement("input");
//         input.type = "file";
//         input.accept = "image/*,video/*";
//         input.multiple = false; // Измените на true, если нужно выбирать несколько файлов одновременно

//         input.addEventListener("change", function (event) {
//             const file = event.target.files[0];
//             if (!file) return;

//             // Лимит в 10 файлов
//             if (attachedFiles.length >= 10) {
//                 alert("Нельзя прикрепить больше 10 файлов!");
//                 return;
//             }

//             const reader = new FileReader();
//             reader.onload = function (e) {
//                 // Формируем объект с данными файла
//                 const fileData = {
//                     type: file.type,
//                     url: e.target.result
//                 };
//                 attachedFiles.push(fileData);

//                 // Создаём обёртку для превью с кнопкой удаления
//                 const wrapper = document.createElement("div");
//                 wrapper.style.position = "relative";

//                 const isImage = file.type.startsWith("image");
//                 const mediaElement = document.createElement(isImage ? "img" : "video");
//                 mediaElement.src = fileData.url;
//                 mediaElement.style.maxWidth = "50px";
//                 mediaElement.style.maxHeight = "50px";
//                 mediaElement.style.borderRadius = "10px";
//                 if (!isImage) {
//                     mediaElement.controls = true;
//                 }
//                 // При клике открываем модальное окно с увеличенной версией
//                 mediaElement.style.cursor = "pointer";
//                 mediaElement.addEventListener("click", function () {
//                     const index = attachedFiles.indexOf(fileData);
//                     openMediaModal(attachedFiles, index);
//                 });

//                 // Кнопка «×» для удаления превью
//                 const removeBtn = document.createElement("button");
//                 removeBtn.textContent = "×";
//                 removeBtn.classList.add("close-btn");
//                 removeBtn.style.position = "absolute";
//                 removeBtn.style.top = "-5px";
//                 removeBtn.style.right = "-5px";
//                 removeBtn.style.background = "rgba(0, 0, 0, 0.6)";
//                 removeBtn.style.color = "#fff";
//                 removeBtn.style.border = "none";
//                 removeBtn.style.cursor = "pointer";
//                 removeBtn.style.borderRadius = "50%";
//                 removeBtn.style.width = "20px";
//                 removeBtn.style.height = "20px";
//                 removeBtn.addEventListener("click", function () {
//                     attachedFiles = attachedFiles.filter(f => f !== fileData);
//                     wrapper.remove();
//                 });

//                 wrapper.appendChild(mediaElement);
//                 wrapper.appendChild(removeBtn);
//                 attachedMediaContainer.appendChild(wrapper);
//             };
//             reader.readAsDataURL(file);
//         });

//         input.click();
//     });

//     // Обработчик кнопки «Отправить»
//     sendBtn.addEventListener("click", sendMessage);
// });

// /* Отправка сообщения с текстом и прикреплёнными файлами */
// function sendMessage() {
//     const messageInput = document.getElementById("message-input");
//     const text = messageInput.value.trim();
//     if (!text && attachedFiles.length === 0) return;

//     // Контейнер для сообщений (предполагается, что он имеет класс .chat-messages)
//     const chatMessages = document.querySelector(".chat-messages");
//     const newMessage = document.createElement("div");
//     newMessage.classList.add("chat-message", "user");

//     // Добавляем текст сообщения
//     if (text) {
//         const textNode = document.createElement("div");
//         textNode.textContent = text;
//         newMessage.appendChild(textNode);
//     }

//     // Сохраняем копию прикреплённых файлов для данного сообщения
//     const messageFiles = attachedFiles.slice();

//     // Добавляем прикреплённые файлы (превью с максимальной шириной 200px)
//     messageFiles.forEach((fileData, index) => {
//         const isImage = fileData.type.startsWith("image");
//         const mediaElement = document.createElement(isImage ? "img" : "video");
//         mediaElement.src = fileData.url;
//         mediaElement.style.maxWidth = "200px";
//         mediaElement.style.display = "block";
//         mediaElement.style.marginTop = "5px";
//         if (!isImage) {
//             mediaElement.controls = true;
//         }
//         mediaElement.style.cursor = "pointer";
//         // При клике открываем модальное окно с галереей из этого сообщения
//         mediaElement.addEventListener("click", function () {
//             openMediaModal(messageFiles, index);
//         });
//         newMessage.appendChild(mediaElement);
//     });

//     chatMessages.appendChild(newMessage);

//     // Очищаем поле ввода и блок прикреплённых файлов
//     messageInput.value = "";
//     attachedFiles = [];
//     document.getElementById("attached-media-container").innerHTML = "";
//     resizeInput(messageInput);
// }

// /* Функция открытия модального окна для просмотра медиа с возможностью листания */
// function openMediaModal(gallery, currentIndex) {
//     let modal = document.getElementById("media-modal");
//     if (!modal) {
//         modal = document.createElement("div");
//         modal.id = "media-modal";
//         modal.style.position = "fixed";
//         modal.style.top = "0";
//         modal.style.left = "0";
//         modal.style.width = "100%";
//         modal.style.height = "100%";
//         modal.style.backgroundColor = "rgba(0,0,0,0.8)";
//         modal.style.display = "flex";
//         modal.style.alignItems = "center";
//         modal.style.justifyContent = "center";
//         modal.style.zIndex = "10000";
//         document.body.appendChild(modal);
//         modal.addEventListener("click", function () {
//             modal.style.display = "none";
//         });
//     } else {
//         modal.innerHTML = "";
//         modal.style.display = "flex";
//     }

//     const mediaContainer = document.createElement("div");
//     mediaContainer.style.position = "relative";

//     const fileData = gallery[currentIndex];
//     let media;
//     if (fileData.type.startsWith("image")) {
//         media = document.createElement("img");
//         media.src = fileData.url;
//         media.style.maxWidth = "80%";
//         media.style.maxHeight = "80%";
//     } else {
//         media = document.createElement("video");
//         media.src = fileData.url;
//         media.controls = true;
//         media.style.maxWidth = "90%";
//         media.style.maxHeight = "90%";
//     }
//     mediaContainer.appendChild(media);
//     modal.appendChild(mediaContainer);

//     // Если в галерее больше одного файла, добавляем кнопки для навигации
//     if (gallery.length > 1) {
//         const leftArrow = document.createElement("button");
//         leftArrow.textContent = "<";
//         leftArrow.style.position = "absolute";
//         leftArrow.style.left = "10px";
//         leftArrow.style.top = "50%";
//         leftArrow.style.transform = "translateY(-50%)";
//         leftArrow.style.fontSize = "2em";
//         leftArrow.style.background = "none";
//         leftArrow.style.border = "none";
//         leftArrow.style.color = "#fff";
//         leftArrow.style.cursor = "pointer";
//         leftArrow.addEventListener("click", function (e) {
//             e.stopPropagation();
//             let newIndex = currentIndex - 1;
//             if (newIndex < 0) newIndex = gallery.length - 1;
//             openMediaModal(gallery, newIndex);
//         });
//         modal.appendChild(leftArrow);

//         const rightArrow = document.createElement("button");
//         rightArrow.textContent = ">";
//         rightArrow.style.position = "absolute";
//         rightArrow.style.right = "10px";
//         rightArrow.style.top = "50%";
//         rightArrow.style.transform = "translateY(-50%)";
//         rightArrow.style.fontSize = "2em";
//         rightArrow.style.background = "none";
//         rightArrow.style.border = "none";
//         rightArrow.style.color = "#fff";
//         rightArrow.style.cursor = "pointer";
//         rightArrow.addEventListener("click", function (e) {
//             e.stopPropagation();
//             let newIndex = currentIndex + 1;
//             if (newIndex >= gallery.length) newIndex = 0;
//             openMediaModal(gallery, newIndex);
//         });
//         modal.appendChild(rightArrow);
//     }

//     // Предотвращаем закрытие модального окна при клике по контейнеру с медиа
//     mediaContainer.addEventListener("click", function (e) {
//         e.stopPropagation();
//     });
// }







// Показывает оверлей поиска
function showSearchOverlay() {
    const mainChatList = document.getElementById("main-chat-list");
    const searchOverlay = document.getElementById("search-overlay");
    mainChatList.style.display = "none";
    searchOverlay.style.display = "flex";
}

// Скрывает оверлей поиска, если нет текста
function hideSearchOverlayIfEmpty() {
    const val = document.getElementById("search-input").value.trim();
    const mainChatList = document.getElementById("main-chat-list");
    const searchOverlay = document.getElementById("search-overlay");
    if (!val) {
        searchOverlay.style.display = "none";
        mainChatList.style.display = "block";
    }
}

// Фильтр чатов по имени
function handleSearchInput() {
    const q = document.getElementById("search-input").value.toLowerCase();
    const results = document.getElementById("search-results");
    results.innerHTML = "";

    const matches = chatsData.filter(c => c.customer_name.toLowerCase().includes(q));
    if (matches.length) {
        matches.forEach(chat => {
            const el = document.createElement("div");
            el.classList.add("chat-item");
            el.onclick = () => navigateToChat(chat.customer_id, chat.customer_name);
            el.innerHTML = `
                <img src="${chat.customer_avatar}" alt="Avatar" class="chat-avatar">
                <div class="chat-details">
                    <p class="chat-name">${chat.customer_name}</p>
                    <p class="chat-message">${chat.last_message || "Нет сообщений"}</p>
                </div>
            `;
            results.appendChild(el);
        });
    } else {
        const p = document.createElement("p");
        p.textContent = "Ничего не найдено";
        p.classList.add("no-results");
        results.appendChild(p);
    }
}

// Рендер списка чатов при загрузке страницы
function loadChats() {
    const list = document.getElementById("main-chat-list");
    list.innerHTML = "";
    chatsData.forEach(chat => {
        const lastMsg = chat.last_message || "Нет сообщений";
        const lastTime = chat.last_time
            ? new Date(chat.last_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
            : "";
        const el = document.createElement("div");
        el.classList.add("chat-item");
        el.onclick = () => navigateToChat(chat.customer_id, chat.customer_name);
        el.innerHTML = `
            <img src="${chat.customer_avatar}" alt="Avatar" class="chat-avatar">
            <div class="chat-details">
                <p class="chat-name">${chat.customer_name}</p>
                <p class="chat-message">${lastMsg}</p>
            </div>
            <div class="chat-time">${lastTime}</div>
        `;
        list.appendChild(el);
    });
}

// Переход в чат и загрузка истории
async function navigateToChat(customerId, customerName) {
    document.getElementById("main-chat-list").style.display = "none";
    const dialog = document.getElementById("chat-dialog");
    dialog.style.display = "flex";
    document.getElementById("chat-title").textContent = customerName;

    try {
        const resp = await fetch(`/${customerId}/messages?agent_id=${agentId}`);
        if (!resp.ok) throw new Error();
        const data = await resp.json();
        const container = document.getElementById("chat-messages");
        container.innerHTML = "";

        data.history.forEach(msg => {
            const time = msg.created_at
                ? new Date(msg.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
                : "";
            const isImage = /\.(jpe?g|png|gif|webp)$/i.test(msg.content);
            const roleClass = msg.role === "user" ? "user" : "ai";
            const wrapper = document.createElement("div");
            wrapper.className = `chat-message ${roleClass}` + (isImage ? " image" : "");

            if (isImage) {
                wrapper.innerHTML = `
                    <img src="${msg.content}" class="message-img"/>
                    <div class="image-time-container">
                      <span class="message-time">${time}</span>
                    </div>
                `;
            } else {
                wrapper.innerHTML = `
                    <span class="message-text">${msg.content}</span>
                    <span class="message-time">${time}</span>
                `;
            }
            container.appendChild(wrapper);
        });

        container.scrollTop = container.scrollHeight;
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
    // Attach
    document.querySelector(".attach-button").addEventListener("click", () => {
        const inp = document.createElement("input");
        inp.type = "file";
        inp.accept = "image/*,video/*";
        inp.multiple = false;
        inp.onchange = ev => {
            const file = ev.target.files[0];
            if (!file) return;
            if (attachedFiles.length >= 10) {
                alert("Нельзя прикрепить больше 10 файлов!");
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

// Отправка сообщения с текстом и файлами
function sendMessage() {
    const inp = document.getElementById("message-input");
    const text = inp.value.trim();
    if (!text && attachedFiles.length === 0) return;

    const container = document.querySelector(".chat-messages");
    const msgWrap = document.createElement("div");
    msgWrap.classList.add("chat-message", "user");
    if (attachedFiles.some(f => f.type.startsWith("image"))) {
        msgWrap.classList.add("image");
    }

    if (text) {
        const div = document.createElement("div");
        div.classList.add("message-text");
        div.textContent = text;
        msgWrap.appendChild(div);
    }

    const files = attachedFiles.slice();
    files.forEach((f, idx) => {
        const isImg = f.type.startsWith("image");
        const el = document.createElement(isImg ? "img" : "video");
        el.src = f.url;
        el.style.maxWidth = "200px";
        el.style.display = "block";
        el.style.marginTop = "5px";
        if (!isImg) el.controls = true;
        el.style.cursor = "pointer";
        el.onclick = () => openMediaModal(files, idx);
        msgWrap.appendChild(el);
    });

    // Время для картинки или текста
    const timeCont = document.createElement("div");
    if (msgWrap.classList.contains("image")) {
      timeCont.classList.add("image-time-container");
    }
    const sp = document.createElement("span");
    sp.classList.add("message-time");
    sp.textContent = new Date().toLocaleTimeString([], { hour:'2-digit', minute:'2-digit' });
    timeCont.appendChild(sp);
    msgWrap.appendChild(timeCont);

    container.appendChild(msgWrap);
    container.scrollTop = container.scrollHeight;

    // Очистка
    inp.value = "";
    resetInputHeight(inp);
    attachedFiles = [];
    renderAttachedPreviews();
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

// Инициализация
loadChats();
};

