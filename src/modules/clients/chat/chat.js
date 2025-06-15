// // Глобальные переменные и вспомогательные функции
// let attachedFiles = []; // Массив для прикреплённых файлов

// // Функция для автоматической подгонки высоты текстового поля
// function resizeInput(element) {
//   element.style.height = "auto";
//   element.style.height = element.scrollHeight + "px";
// }

// // Заглушка для функции открытия модального окна с медиаконтентом
// function openMediaModal(files, index) {
//   // Здесь можно реализовать показ модального окна с выбранным медиа-файлом.
//   // Пока просто выводим URL файла в showNotification.
//   showNotification("Открытие медиа: " + files[index].url);
// }

// // Основная функция отправки сообщения
// async function sendMessage() {
//   const messageInput = document.getElementById("message-input");
//   const chatMessages = document.querySelector(".chat-messages");
//   const text = messageInput.value.trim();

//   // Проверяем, есть ли текст или прикрепленные файлы
//   if (!text && attachedFiles.length === 0) return;

//   // Создаем элемент сообщения пользователя
//   const newMessage = document.createElement("div");
//   newMessage.classList.add("chat-message", "user");
//   const currentTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

//   if (text) {
//     const textNode = document.createElement("div");
//     textNode.classList.add("message-text");
//     textNode.textContent = text;
//     newMessage.appendChild(textNode);

//     const timeNode = document.createElement("span");
//     timeNode.classList.add("message-time");
//     timeNode.textContent = currentTime;
//     newMessage.appendChild(timeNode);
//   }

//   // Добавляем прикрепленные файлы (если есть)
//   const messageFiles = attachedFiles.slice();
//   messageFiles.forEach((fileData, index) => {
//     const isImage = fileData.type.startsWith("image");
//     const mediaElement = document.createElement(isImage ? "img" : "video");
//     mediaElement.src = fileData.url;
//     mediaElement.style.maxWidth = "200px";
//     mediaElement.style.display = "block";
//     mediaElement.style.marginTop = "5px";
//     if (!isImage) {
//       mediaElement.controls = true;
//     }
//     mediaElement.style.cursor = "pointer";
//     mediaElement.addEventListener("click", () => openMediaModal(messageFiles, index));
//     newMessage.appendChild(mediaElement);
//   });

//   chatMessages.appendChild(newMessage);
//   chatMessages.scrollTop = chatMessages.scrollHeight;

//   // Очищаем поле ввода и прикрепленные файлы
//   messageInput.value = "";
//   attachedFiles = [];
//   document.getElementById("attached-media-container").innerHTML = "";
//   resizeInput(messageInput);

//   // Отправляем сообщение на сервер, если есть текст
//   if (text) {
//     try {
//       const response = await fetch('/chat', {
//         method: 'POST',
//         headers: {'Content-Type': 'application/json'},
//         body: JSON.stringify({ message: text }),
//       });

//       if (!response.ok) {
//         throw new Error('Ошибка сети');
//       }

//       const data = await response.json();
//       const aiResponse = data.response;

//       // Создаем элемент для ответа чат-бота
//       const aiMessage = document.createElement("div");
//       aiMessage.classList.add("chat-message", "ai");
//       aiMessage.innerHTML = `
//                 <span class="message-text">${aiResponse}</span>
//                 <span class="message-time">${currentTime}</span>
//             `;
//       chatMessages.appendChild(aiMessage);
//       chatMessages.scrollTop = chatMessages.scrollHeight;
//     } catch (error) {
//       console.error('Ошибка при отправке сообщения:', error);
//       const errorMessage = document.createElement("div");
//       errorMessage.classList.add("chat-message", "error");
//       errorMessage.textContent = "Ошибка: не удалось получить ответ от чат-бота";
//       chatMessages.appendChild(errorMessage);
//       chatMessages.scrollTop = chatMessages.scrollHeight;
//     }
//   }
// }