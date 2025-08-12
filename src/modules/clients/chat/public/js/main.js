// import { sendMessage, addAttachedFile, getAttachedFiles, clearAttachedFiles, resizeInput } from '/chat/js/chat.js';
import { sendMessage, resizeInput } from '/chat/js/chat.js';
import { initMediaDOM } from '/chat/js/media.js';

document.addEventListener("DOMContentLoaded", async function () {
    const messageInput = document.getElementById("message-input");
    const sendBtn = document.querySelector(".send-button");
    const chatApp = document.getElementById("chat-app");
    const customerId = chatApp.dataset.customerId;

    // 1) подтягиваем историю
    try {
        const res = await fetch(`/chat/history/${customerId}`);
        if (res.ok) {
            const history = await res.json();
            const chatMessages = document.getElementById("chat-messages");
            history.forEach(msg => {
                const el = document.createElement("div");
                el.classList.add("chat-message", msg.role === "user" ? "user" : "ai");
                el.innerHTML = `
                    <div class="message-text">${msg.content}</div>
                    <span class="message-time">${new Date(msg.created_at).toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'})}</span>
                `;
                chatMessages.appendChild(el);
            });
            chatMessages.scrollTop = chatMessages.scrollHeight;
        }
    } catch (e) {
        console.error("Не удалось загрузить историю:", e);
    }

    // Авто‑рост textarea
    messageInput.addEventListener("input", () => resizeInput(messageInput));

    // Добавлено: Enter для отправки
    messageInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    // Инициализируем общую логику медиа (initMediaDOM сам повесит обработчик на .attach-button)
    initMediaDOM();

    // // Отправка
    // sendBtn.addEventListener("click", () => {
    //     const text = messageInput.value.trim();
    //     if (!text) return;

    //     // рисуем ваше сообщение локально...
    //     socket.send(JSON.stringify({ message: text }));
    //     messageInput.value = "";
    // });
    
    // // Обработчик кнопки "Прикрепить"
    // attachButton.addEventListener("click", function () {
    //     const input = document.createElement("input");
    //     input.type = "file";
    //     input.accept = "image/*,video/*,.png,.jpg,.jpeg,.gif";
    //     input.multiple = false;

    //     input.addEventListener("change", function (event) {
    //         const file = event.target.files[0];
    //         if (!file) return;

    //         // Проверка на лимит прикреплённых файлов
    //         if (attachedMediaContainer.children.length >= 10) {
    //             showNotification("Нельзя прикрепить больше 10 файлов!");
    //             return;
    //         }

    //         const reader = new FileReader();
    //         reader.onload = function (e) {
    //             const fileData = {
    //                 type: file.type,
    //                 url: e.target.result
    //             };

    //             // Добавляем файл в массив прикреплённых
    //             addAttachedFile(fileData);

    //             // Создаём обёртку для превью с кнопкой удаления
    //             const wrapper = document.createElement("div");
    //             wrapper.style.position = "relative";

    //             const isImage = file.type.startsWith("image");
    //             const mediaElement = document.createElement(isImage ? "img" : "video");
    //             mediaElement.src = fileData.url;
    //             mediaElement.style.maxWidth = "50px";
    //             mediaElement.style.maxHeight = "50px";
    //             mediaElement.style.borderRadius = "10px";
    //             if (!isImage) {
    //                 mediaElement.controls = true;
    //             }
    //             mediaElement.style.cursor = "pointer";
    //             mediaElement.addEventListener("click", function () {
    //                 const index = Array.from(attachedMediaContainer.children).indexOf(wrapper);
    //                 openMediaModal(getAttachedFiles(), index);
    //             });

    //             // Кнопка удаления превью
    //             const removeBtn = document.createElement("button");
    //             removeBtn.textContent = "×";
    //             removeBtn.classList.add("close-btn");
    //             removeBtn.style.position = "absolute";
    //             removeBtn.style.top = "-5px";
    //             removeBtn.style.right = "-5px";
    //             removeBtn.style.background = "rgba(0, 0, 0, 0.6)";
    //             removeBtn.style.color = "#fff";
    //             removeBtn.style.border = "none";
    //             removeBtn.style.cursor = "pointer";
    //             removeBtn.style.borderRadius = "50%";
    //             removeBtn.style.width = "20px";
    //             removeBtn.style.height = "20px";
    //             removeBtn.addEventListener("click", function () {
    //                 wrapper.remove();
    //             });

    //             wrapper.appendChild(mediaElement);
    //             wrapper.appendChild(removeBtn);
    //             attachedMediaContainer.appendChild(wrapper);
    //         };

    //         reader.readAsDataURL(file);
    //     });
    //     input.click();
    // });

    // Обработчик кнопки "Отправить" - используем sendMessage из chat.js
    sendBtn.addEventListener("click", sendMessage);

    const clearBtn = document.getElementById("clear-history");
    if (clearBtn) {
        clearBtn.addEventListener("click", async () => {
            if (!confirm("Вы уверены, что хотите очистить переписку с AI-агентом?")) return;
            try {
                const resp = await fetch(`/chat/history/${customerId}`, {
                    method: "DELETE",
                });
                if (!resp.ok) throw new Error(`Ошибка ${resp.status}`);

                // Успешно удалено - очищаем интерфейс
                const messages = document.getElementById("chat-messages");
                if (messages) messages.innerHTML = "";
                showNotification("История очищена");
            } catch (err) {
                console.error("Не удалось очистить историю:", err);
                showNotification("Ошибка при очистке истории");
            }
        });
    }
});