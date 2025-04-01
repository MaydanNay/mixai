// Глобальные переменные и вспомогательные функции
window.attachedFiles = []; // Глобальная переменная для прикреплённых файлов

window.resizeInput = function(element) {
  element.style.height = "auto";
  element.style.height = element.scrollHeight + "px";
};

window.openMediaModal = function(files, index) {
  // Заглушка для показа медиа (замените на нужную функциональность)
  alert("Открытие медиа: " + files[index].url);
};

// Асинхронная функция отправки сообщения
async function sendMessage() {
  const messageInput = document.getElementById("message-input");
  const chatMessages = document.querySelector(".chat-messages");
  const text = messageInput.value.trim();

  // Если нет текста и прикреплённых файлов, ничего не делаем
  if (!text && window.attachedFiles.length === 0) return;

  // Создаём элемент нового сообщения (сообщение пользователя)
  const newMessage = document.createElement("div");
  newMessage.classList.add("chat-message", "user");
  const currentTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

  if (text) {
    const textNode = document.createElement("div");
    textNode.classList.add("message-text");
    textNode.textContent = text;
    newMessage.appendChild(textNode);

    const timeNode = document.createElement("span");
    timeNode.classList.add("message-time");
    timeNode.textContent = currentTime;
    newMessage.appendChild(timeNode);
  }

  // Добавляем прикреплённые файлы (если есть)
  const messageFiles = window.attachedFiles.slice();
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
    mediaElement.addEventListener("click", () => window.openMediaModal(messageFiles, index));
    newMessage.appendChild(mediaElement);
  });

  // Добавляем сообщение пользователя в чат и прокручиваем вниз
  chatMessages.appendChild(newMessage);
  chatMessages.scrollTop = chatMessages.scrollHeight;

  // Очищаем поле ввода и прикреплённые файлы
  messageInput.value = "";
  window.attachedFiles = [];
  const attachedMediaContainer = document.getElementById("attached-media-container");
  if (attachedMediaContainer) {
    attachedMediaContainer.innerHTML = "";
  }
  window.resizeInput(messageInput);

  // Если есть текст, отправляем его на сервер и обрабатываем ответ
  if (text) {
    try {
      const response = await fetch('/chat', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ message: text }),
      });

      if (!response.ok) {
        throw new Error('Ошибка сети');
      }

      const data = await response.json();
      const aiResponse = data.response;
      const aiTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

      // Создаём элемент сообщения чат-бота (AI)
      const aiMessage = document.createElement("div");
      aiMessage.classList.add("chat-message", "ai");
      aiMessage.innerHTML = `
        <span class="message-text">${aiResponse}</span>
        <span class="message-time">${aiTime}</span>
      `;
      chatMessages.appendChild(aiMessage);
      chatMessages.scrollTop = chatMessages.scrollHeight;
    } catch (error) {
      console.error('Ошибка при отправке сообщения:', error);
      const errorMessage = document.createElement("div");
      errorMessage.classList.add("chat-message", "error");
      errorMessage.textContent = "Ошибка: не удалось получить ответ от чат-бота";
      chatMessages.appendChild(errorMessage);
      chatMessages.scrollTop = chatMessages.scrollHeight;
    }
  }
}

// Привязываем обработчик нажатия клавиши Enter после загрузки DOM
document.addEventListener("DOMContentLoaded", () => {
  const messageInput = document.getElementById("message-input");
  if (messageInput) {
    messageInput.addEventListener("keydown", function(event) {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault(); // Предотвращаем перенос строки
        sendMessage();
      }
    });
  } else {
    console.error("Элемент с id 'message-input' не найден");
  }
});

// Прокручиваем область сообщений вниз после полной загрузки страницы
window.addEventListener('load', () => {
  const chatMessages = document.getElementById('chat-messages');
  chatMessages.scrollTop = chatMessages.scrollHeight;
});
