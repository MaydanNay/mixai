function showSearchOverlay() {
    const mainChatList = document.getElementById("main-chat-list");
    const searchOverlay = document.getElementById("search-overlay");

    if (mainChatList.style.display !== "none") {
        mainChatList.style.display = "none";
    }
    searchOverlay.style.display = "flex";
}

function hideSearchOverlayIfEmpty() {
    const searchInput = document.getElementById("search-input").value.trim();
    const mainChatList = document.getElementById("main-chat-list");
    const searchOverlay = document.getElementById("search-overlay");

    if (!searchInput) {
        if (searchOverlay.style.display !== "none") {
            searchOverlay.style.display = "none";
        }
        mainChatList.style.display = "block";
    }
}

function handleSearchInput() {
    const searchInput = document.getElementById("search-input").value.toLowerCase();
    const searchResults = document.getElementById("search-results");

    // Очистить результаты поиска
    searchResults.innerHTML = "";

    // Список всех чатов
    const chats = [
        { name: "Назерке", message: "У вас нет подключенных AI-сотрудников", avatar: "avatar1.png" },
        { name: "Асель", message: "Как дела?", avatar: "avatar2.png" },
        { name: "Бекжан", message: "Привет, нужно обсудить проект!", avatar: "avatar3.png" },
    ];

    // Фильтрация чатов
    const filteredChats = chats.filter(
        chat =>
            chat.name.toLowerCase().includes(searchInput) ||
            chat.message.toLowerCase().includes(searchInput)
    );

    // Если результаты есть
    if (filteredChats.length > 0) {
        filteredChats.forEach(chat => {
            const chatItem = document.createElement("div");
            chatItem.classList.add("chat-item");
            chatItem.innerHTML = `
                <img src="${chat.avatar}" alt="Avatar" class="chat-avatar">
                <div class="chat-details">
                    <p class="chat-name">${chat.name}</p>
                    <p class="chat-message">${chat.message}</p>
                </div>
            `;
            searchResults.appendChild(chatItem);
        });
    } else {
        // Если результатов нет
        const noResults = document.createElement("p");
        noResults.textContent = "Ничего не найдено";
        noResults.classList.add("no-results");
        searchResults.appendChild(noResults);
    }
}



// ///////////////////////////////////////////////////////////////////////////////////////////////////////////////

// Загрузка списка чатов из БД
async function loadChats() {
    const agentId = document.getElementById("agent_id");
    const businessId = document.getElementById("business_id");

    try {
        const response = await fetch(`/chats`);
        if (!response.ok) throw new Error("Ошибка загрузки чатов");
        const data = await response.json();
        const chats = data.chats;

        const mainChatList = document.getElementById("main-chat-list");
        mainChatList.innerHTML = ""; // Очистить текущий список

        chats.forEach(chat => {
            const chatItem = document.createElement("div");
            chatItem.classList.add("chat-item");
            chatItem.onclick = () => navigateToChat(chat.customer_id, chat.customer_name);
            chatItem.innerHTML = `
                <img src="/chat/images/defaultavatar.png" alt="Avatar" class="chat-avatar">
                <div class="chat-details">
                    <p class="chat-name">${chat.customer_name}</p>
                    <p class="chat-message">Последнее сообщение...</p> <!-- Здесь можно добавить последнее сообщение -->
                </div>
                <div class="chat-time">время</div> <!-- Здесь можно добавить время -->
            `;
            mainChatList.appendChild(chatItem);
        });
    } catch (error) {
        console.error("Ошибка при загрузке чатов:", error);
    }
}

// Переход к чату и загрузка истории сообщений
async function navigateToChat(customerId, customerName) {
    // Скрыть список чатов
    document.getElementById("main-chat-list").style.display = "none";

    // Показать диалог
    const chatDialog = document.getElementById("chat-dialog");
    chatDialog.style.display = "flex";

    // Обновить заголовок диалога
    document.getElementById("chat-title").textContent = customerName;

    // Загрузить историю сообщений
    try {
        const response = await fetch(`/${customerId}/messages?agent_id=${agentId}`);
        if (!response.ok) throw new Error("Ошибка загрузки сообщений");
        const data = await response.json();
        const messages = data.messages;

        const chatMessages = document.getElementById("chat-messages");
        chatMessages.innerHTML = ""; // Очистить текущие сообщения

        messages.forEach(msg => {
            const messageElement = document.createElement("div");
            messageElement.className = `chat-message ${msg.role === "user" ? "user" : "assistant"}`;
            messageElement.innerHTML = `
                <span class="message-text">${msg.content}</span>
                <span class="message-time">${new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
            `;
            chatMessages.appendChild(messageElement);
        });

        // Прокрутить к последнему сообщению
        chatMessages.scrollTop = chatMessages.scrollHeight;
    } catch (error) {
        console.error("Ошибка при загрузке сообщений:", error);
    }
}

// Возврат к списку чатов
function backToChatList() {
    document.getElementById("main-chat-list").style.display = "block";
    document.getElementById("chat-dialog").style.display = "none";
}

// Загрузка чатов при загрузке страницы
document.addEventListener("DOMContentLoaded", loadChats);

// ///////////////////////////////////////////////////////////////////////////////////////////////////////////////


function sendMessage() {
    const input = document.getElementById("message-input");
    const message = input.value.trim();
    if (message) {
        const chatMessages = document.getElementById("chat-messages");
        const newMessage = document.createElement("p");
        newMessage.textContent = `Вы: ${message}`;
        chatMessages.appendChild(newMessage);

        // Очищаем поле ввода
        input.value = "";

        // Сразу после отправки сбрасываем высоту
        resetInputHeight(input);
    }
}

function resizeInput(input) {
    // Сбрасываем высоту, чтобы она пересчитывалась
    input.style.height = "auto";
    input.style.height = input.scrollHeight + "px"; // Устанавливаем высоту на основе содержимого


    // Обработчик нажатия клавиши Enter
document.getElementById("message-input").addEventListener('keydown', function(event) {
    if (event.key === 'Enter' && !event.shiftKey) { // Отправляем сообщение только по нажатию Enter
        event.preventDefault(); // Предотвращаем стандартное поведение (перевод строки)
        sendMessage(); // Отправляем сообщение
    }
});

    // Ограничиваем максимальную высоту
    const maxHeight = 120;
    if (input.scrollHeight > maxHeight) {
        input.style.height = maxHeight + "px"; // Устанавливаем максимальную высоту
        input.style.overflowY = "scroll"; // Включаем прокрутку
    } else {
        input.style.overflowY = "hidden"; // Убираем прокрутку, если текста меньше
    }
}

// Функция для сброса высоты после отправки сообщения
function resetInputHeight(input) {
    input.style.height = "26px"; // Возвращаем высоту в начальное состояние
    input.style.overflowY = "hidden"; // Убираем прокрутку
}

// Отслеживаем изменения в поле ввода
const inputField = document.getElementById("message-input");
inputField.addEventListener("input", function () {
    resizeInput(inputField);
});


function sendMessage() {
    const messageInput = document.getElementById("message-input");
    const chatMessages = document.getElementById("chat-messages");

    const messageText = messageInput.value.trim(); // Получаем текст сообщения
    if (!messageText) return; // Не отправляем пустые сообщения

    const currentTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }); // Текущее время

    // Создаем элемент сообщения
    const messageElement = document.createElement("div");
    messageElement.className = "chat-message user";
    messageElement.innerHTML = `
        <span class="message-text">${messageText}</span>
        <span class="message-time">${currentTime}</span>
    `;

    // Добавляем сообщение в начало контейнера
    chatMessages.prepend(messageElement);

    // Прокручиваем контейнер вниз, чтобы показать последнее сообщение
    chatMessages.scrollTop = chatMessages.scrollHeight;

    // Очищаем поле ввода
    messageInput.value = "";

    // Сразу после отправки сбрасываем высоту поля ввода
    resetInputHeight(messageInput);
}

// Функция для сброса высоты поля ввода
function resetInputHeight(input) {
    input.style.height = "26px"; // Возвращаем начальную высоту
    input.style.overflowY = "hidden"; // Отключаем прокрутку
}

// Обработчик для кнопки прикрепления
document.querySelector('.attach-button').addEventListener('click', () => {
    alert("Здесь будет функционал для прикрепления файлов.");
});

// Обработчик нажатия клавиши Enter
document.getElementById("message-input").addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey) { // Если не нажата клавиша Shift
        event.preventDefault(); // Предотвращаем стандартное поведение (перевод строки)
        sendMessage(); // Отправляем сообщение
    }
});

// ===========================================================================================

let attachedFiles = []; // Массив для хранения данных о прикреплённых файлах

document.addEventListener("DOMContentLoaded", function () {
    const attachButton = document.querySelector(".attach-button");
    const attachedMediaContainer = document.getElementById("attached-media-container");
    const messageInput = document.getElementById("message-input");
    const sendBtn = document.querySelector(".send-button");

    // Отправка сообщения по нажатию Enter (без Shift)
    messageInput.addEventListener("keydown", function (e) {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    // Обработчик кнопки «Прикрепить»
    attachButton.addEventListener("click", function () {
        const input = document.createElement("input");
        input.type = "file";
        input.accept = "image/*,video/*";
        input.multiple = false; // Измените на true, если нужно выбирать несколько файлов одновременно

        input.addEventListener("change", function (event) {
            const file = event.target.files[0];
            if (!file) return;

            // Лимит в 10 файлов
            if (attachedFiles.length >= 10) {
                alert("Нельзя прикрепить больше 10 файлов!");
                return;
            }

            const reader = new FileReader();
            reader.onload = function (e) {
                // Формируем объект с данными файла
                const fileData = {
                    type: file.type,
                    url: e.target.result
                };
                attachedFiles.push(fileData);

                // Создаём обёртку для превью с кнопкой удаления
                const wrapper = document.createElement("div");
                wrapper.style.position = "relative";

                const isImage = file.type.startsWith("image");
                const mediaElement = document.createElement(isImage ? "img" : "video");
                mediaElement.src = fileData.url;
                mediaElement.style.maxWidth = "50px";
                mediaElement.style.maxHeight = "50px";
                mediaElement.style.borderRadius = "10px";
                if (!isImage) {
                    mediaElement.controls = true;
                }
                // При клике открываем модальное окно с увеличенной версией
                mediaElement.style.cursor = "pointer";
                mediaElement.addEventListener("click", function () {
                    const index = attachedFiles.indexOf(fileData);
                    openMediaModal(attachedFiles, index);
                });

                // Кнопка «×» для удаления превью
                const removeBtn = document.createElement("button");
                removeBtn.textContent = "×";
                removeBtn.classList.add("close-btn");
                removeBtn.style.position = "absolute";
                removeBtn.style.top = "-5px";
                removeBtn.style.right = "-5px";
                removeBtn.style.background = "rgba(0, 0, 0, 0.6)";
                removeBtn.style.color = "#fff";
                removeBtn.style.border = "none";
                removeBtn.style.cursor = "pointer";
                removeBtn.style.borderRadius = "50%";
                removeBtn.style.width = "20px";
                removeBtn.style.height = "20px";
                removeBtn.addEventListener("click", function () {
                    attachedFiles = attachedFiles.filter(f => f !== fileData);
                    wrapper.remove();
                });

                wrapper.appendChild(mediaElement);
                wrapper.appendChild(removeBtn);
                attachedMediaContainer.appendChild(wrapper);
            };
            reader.readAsDataURL(file);
        });

        input.click();
    });

    // Обработчик кнопки «Отправить»
    sendBtn.addEventListener("click", sendMessage);
});

/* Функция авто-увеличения textarea */
function resizeInput(textarea) {
    textarea.style.height = "auto";
    textarea.style.height = textarea.scrollHeight + "px";
}

/* Отправка сообщения с текстом и прикреплёнными файлами */
function sendMessage() {
    const messageInput = document.getElementById("message-input");
    const text = messageInput.value.trim();
    if (!text && attachedFiles.length === 0) return;

    // Контейнер для сообщений (предполагается, что он имеет класс .chat-messages)
    const chatMessages = document.querySelector(".chat-messages");
    const newMessage = document.createElement("div");
    newMessage.classList.add("chat-message", "user");

    // Добавляем текст сообщения
    if (text) {
        const textNode = document.createElement("div");
        textNode.textContent = text;
        newMessage.appendChild(textNode);
    }

    // Сохраняем копию прикреплённых файлов для данного сообщения
    const messageFiles = attachedFiles.slice();

    // Добавляем прикреплённые файлы (превью с максимальной шириной 200px)
    messageFiles.forEach((fileData, index) => {
        const isImage = fileData.type.startsWith("image");
        const mediaElement = document.createElement(isImage ? "img" : "video");
        mediaElement.src = fileData.url;
        mediaElement.style.maxWidth = "200px";
        mediaElement.style.display = "block";
        mediaElement.style.marginTop = "5px";
        if (!isImage) {
            mediaElement.controls = true;
        }
        mediaElement.style.cursor = "pointer";
        // При клике открываем модальное окно с галереей из этого сообщения
        mediaElement.addEventListener("click", function () {
            openMediaModal(messageFiles, index);
        });
        newMessage.appendChild(mediaElement);
    });

    chatMessages.appendChild(newMessage);

    // Очищаем поле ввода и блок прикреплённых файлов
    messageInput.value = "";
    attachedFiles = [];
    document.getElementById("attached-media-container").innerHTML = "";
    resizeInput(messageInput);
}

/* Функция открытия модального окна для просмотра медиа с возможностью листания */
function openMediaModal(gallery, currentIndex) {
    let modal = document.getElementById("media-modal");
    if (!modal) {
        modal = document.createElement("div");
        modal.id = "media-modal";
        modal.style.position = "fixed";
        modal.style.top = "0";
        modal.style.left = "0";
        modal.style.width = "100%";
        modal.style.height = "100%";
        modal.style.backgroundColor = "rgba(0,0,0,0.8)";
        modal.style.display = "flex";
        modal.style.alignItems = "center";
        modal.style.justifyContent = "center";
        modal.style.zIndex = "10000";
        document.body.appendChild(modal);
        modal.addEventListener("click", function () {
            modal.style.display = "none";
        });
    } else {
        modal.innerHTML = "";
        modal.style.display = "flex";
    }

    const mediaContainer = document.createElement("div");
    mediaContainer.style.position = "relative";

    const fileData = gallery[currentIndex];
    let media;
    if (fileData.type.startsWith("image")) {
        media = document.createElement("img");
        media.src = fileData.url;
        media.style.maxWidth = "80%";
        media.style.maxHeight = "80%";
    } else {
        media = document.createElement("video");
        media.src = fileData.url;
        media.controls = true;
        media.style.maxWidth = "90%";
        media.style.maxHeight = "90%";
    }
    mediaContainer.appendChild(media);
    modal.appendChild(mediaContainer);

    // Если в галерее больше одного файла, добавляем кнопки для навигации
    if (gallery.length > 1) {
        const leftArrow = document.createElement("button");
        leftArrow.textContent = "<";
        leftArrow.style.position = "absolute";
        leftArrow.style.left = "10px";
        leftArrow.style.top = "50%";
        leftArrow.style.transform = "translateY(-50%)";
        leftArrow.style.fontSize = "2em";
        leftArrow.style.background = "none";
        leftArrow.style.border = "none";
        leftArrow.style.color = "#fff";
        leftArrow.style.cursor = "pointer";
        leftArrow.addEventListener("click", function (e) {
            e.stopPropagation();
            let newIndex = currentIndex - 1;
            if (newIndex < 0) newIndex = gallery.length - 1;
            openMediaModal(gallery, newIndex);
        });
        modal.appendChild(leftArrow);

        const rightArrow = document.createElement("button");
        rightArrow.textContent = ">";
        rightArrow.style.position = "absolute";
        rightArrow.style.right = "10px";
        rightArrow.style.top = "50%";
        rightArrow.style.transform = "translateY(-50%)";
        rightArrow.style.fontSize = "2em";
        rightArrow.style.background = "none";
        rightArrow.style.border = "none";
        rightArrow.style.color = "#fff";
        rightArrow.style.cursor = "pointer";
        rightArrow.addEventListener("click", function (e) {
            e.stopPropagation();
            let newIndex = currentIndex + 1;
            if (newIndex >= gallery.length) newIndex = 0;
            openMediaModal(gallery, newIndex);
        });
        modal.appendChild(rightArrow);
    }

    // Предотвращаем закрытие модального окна при клике по контейнеру с медиа
    mediaContainer.addEventListener("click", function (e) {
        e.stopPropagation();
    });
}