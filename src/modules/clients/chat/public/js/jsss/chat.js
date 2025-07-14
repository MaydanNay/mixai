// import { openMediaModal } from "/chat/js/media.js";
// import { openImageGallery } from "/chat/js/gallery.js";

// let attachedFiles = []; // Массив для хранения прикреплённых файлов

// // Функция авто-увеличения textarea
// export function resizeInput(textarea) {
//     textarea.style.height = "auto";
//     textarea.style.height = textarea.scrollHeight + "px";
// }

// export function getAttachedFiles() {
//     return attachedFiles;
// }

// export function addAttachedFile(fileData) {
//     attachedFiles.push(fileData);
// }

// export function clearAttachedFiles() {
//     attachedFiles = [];
// }

// export async function sendMessage() {
//     const messageInput = document.getElementById("message-input");
//     const chatMessages = document.querySelector(".chat-messages");
//     const text = messageInput.value.trim();
//     const files = getAttachedFiles();

//     // Если нет текста и файлов — ничего не отправляем
//     if (!text && files.length === 0) return;

//     // Создаём элемент сообщения пользователя
//     const newMessage = document.createElement("div");
//     newMessage.classList.add("chat-message", "user");
//     const currentTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

//     if (text) {
//         const textNode = document.createElement("div");
//         textNode.classList.add("message-text");
//         textNode.textContent = text;
//         newMessage.appendChild(textNode);

//         const timeNode = document.createElement("span");
//         timeNode.classList.add("message-time");
//         timeNode.textContent = currentTime;
//         newMessage.appendChild(timeNode);
//     }

//     // Добавляем прикреплённые файлы
//     const messageFiles = files.slice();
//     messageFiles.forEach((fileData, index) => {
//         const isImage = fileData.type.startsWith("image");
//         const isVideo = fileData.type.startsWith("video");

//         if (isImage) {
//             // Изображения с той же структурой, что у AI
//             newMessage.classList.add("image"); // Добавляем класс .image
//             const imageContainer = document.createElement("div");
//             imageContainer.classList.add("image-time-container");
//             const mediaElement = document.createElement("img");
//             mediaElement.classList.add("message-image");
//             mediaElement.src = fileData.url;
//             mediaElement.alt = "User Image";
//             mediaElement.addEventListener("click", () => openImageGallery(fileData.url));
//             imageContainer.appendChild(mediaElement);
//             const timeNode = document.createElement("span");
//             timeNode.classList.add("message-time");
//             timeNode.textContent = currentTime;
//             imageContainer.appendChild(timeNode);
//             newMessage.appendChild(imageContainer);
//         } else if (isVideo) {
//             // Видео
//             const mediaElement = document.createElement("video");
//             mediaElement.src = fileData.url;
//             mediaElement.controls = true;
//             mediaElement.style.maxWidth = "200px";
//             mediaElement.style.display = "block";
//             mediaElement.style.marginTop = "5px";
//             mediaElement.style.cursor = "pointer";
//             mediaElement.style.borderRadius = "5px";
//             mediaElement.addEventListener("click", () => openMediaModal(messageFiles, index));
//             newMessage.appendChild(mediaElement);
//             const timeNode = document.createElement("span");
//             timeNode.classList.add("message-time");
//             timeNode.textContent = currentTime;
//             newMessage.appendChild(timeNode);
//         } else {
//             // Документы (PDF, Word)
//             const mediaElement = document.createElement("div");
//             mediaElement.textContent = "📄";
//             mediaElement.style.width = "50px";
//             mediaElement.style.height = "50px";
//             mediaElement.style.display = "flex";
//             mediaElement.style.alignItems = "center";
//             mediaElement.style.justifyContent = "center";
//             mediaElement.style.background = "#f0f0f0";
//             mediaElement.style.borderRadius = "5px";
//             mediaElement.style.cursor = "pointer";
//             mediaElement.addEventListener("click", () => openMediaModal(messageFiles, index));
//             newMessage.appendChild(mediaElement);
//             const timeNode = document.createElement("span");
//             timeNode.classList.add("message-time");
//             timeNode.textContent = currentTime;
//             newMessage.appendChild(timeNode);
//         }
//     });

//     chatMessages.appendChild(newMessage);
//     chatMessages.scrollTop = chatMessages.scrollHeight;

//     // Очищаем поле ввода и прикреплённые файлы
//     messageInput.value = "";
//     clearAttachedFiles();
//     document.getElementById("attached-media-container").innerHTML = "";
//     resizeInput(messageInput);

//     // Отправляем сообщение на сервер, если есть текст
//     if (text) {
//         try {
//             const response = await fetch('/chat', {
//                 method: 'POST',
//                 headers: {
//                     'Content-Type': 'application/json',
//                 },
//                 body: JSON.stringify({ message: text }),
//             });

//             if (!response.ok) {
//                 throw new Error('Ошибка сети');
//             }

//             const data = await response.json();
//             const aiResponse = data.response;

//             // Создаём элемент для ответа чат-бота
//             const aiMessage = document.createElement("div");
//             aiMessage.classList.add("chat-message", "ai");
//             aiMessage.innerHTML = `
//                 <span class="message-text">${aiResponse}</span>
//                 <span class="message-time">${currentTime}</span>
//             `;
//             chatMessages.appendChild(aiMessage);
//             chatMessages.scrollTop = chatMessages.scrollHeight;
//         } catch (error) {
//             console.error('Ошибка при отправке сообщения:', error);
//             const errorMessage = document.createElement("div");
//             errorMessage.classList.add("chat-message", "error");
//             errorMessage.textContent = "Ошибка: не удалось получить ответ от чат-бота";
//             chatMessages.appendChild(errorMessage);
//             chatMessages.scrollTop = chatMessages.scrollHeight;
//         }
//     }
// }


// // import { openMediaModal } from "/chat/js/media.js";

// // let attachedFiles = []; // Массив для хранения прикреплённых файлов

// // // Функция авто-увеличения textarea
// // export function resizeInput(textarea) {
// //     textarea.style.height = "auto";
// //     textarea.style.height = textarea.scrollHeight + "px";
// // }

// // export function getAttachedFiles() {
// //     return attachedFiles;
// // }

// // export function addAttachedFile(fileData) {
// //     attachedFiles.push(fileData);
// // }

// // export function clearAttachedFiles() {
// //     attachedFiles = [];
// // }

// // export async function sendMessage() {
// //     const messageInput = document.getElementById("message-input");
// //     const chatMessages = document.querySelector(".chat-messages");
// //     const text = messageInput.value.trim();
// //     const files = getAttachedFiles();

// //     // Если нет текста и файлов — ничего не отправляем
// //     if (!text && attachedFiles.length === 0) return;

// //     // Создаём элемент сообщения пользователя
// //     const newMessage = document.createElement("div");
// //     newMessage.classList.add("chat-message", "user");
// //     const currentTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

// //     if (text) {
// //         const textNode = document.createElement("div");
// //         textNode.classList.add("message-text");
// //         textNode.textContent = text;
// //         newMessage.appendChild(textNode);

// //         const timeNode = document.createElement("span");
// //         timeNode.classList.add("message-time");
// //         timeNode.textContent = currentTime;
// //         newMessage.appendChild(timeNode);
// //     }

// //     // Добавляем прикреплённые файлы (если есть)
// //     const messageFiles = attachedFiles.slice();
// //     messageFiles.forEach((fileData, index) => {
// //         const isImage = fileData.type.startsWith("image");
// //         const mediaElement = document.createElement(isImage ? "img" : "video");
// //         mediaElement.src = fileData.url;
// //         mediaElement.style.maxWidth = "200px";
// //         mediaElement.style.display = "block";
// //         mediaElement.style.marginTop = "5px";
// //         if (!isImage) {
// //             mediaElement.controls = true;
// //         }
// //         mediaElement.style.cursor = "pointer";
// //         mediaElement.addEventListener("click", () => openMediaModal(messageFiles, index));
// //         newMessage.appendChild(mediaElement);
// //     });

// //     chatMessages.appendChild(newMessage);
// //     chatMessages.scrollTop = chatMessages.scrollHeight;

// //     // Очищаем поле ввода и прикреплённые файлы
// //     messageInput.value = "";
// //     clearAttachedFiles();
// //     document.getElementById("attached-media-container").innerHTML = "";
// //     resizeInput(messageInput);

// //     // Отправляем сообщение на сервер, если есть текст
// //     if (text) {
// //         try {
// //             const response = await fetch('/chat', {
// //                 method: 'POST',
// //                 headers: {
// //                     'Content-Type': 'application/json',
// //                 },
// //                 body: JSON.stringify({ message: text }),
// //             });

// //             if (!response.ok) {
// //                 throw new Error('Ошибка сети');
// //             }

// //             const data = await response.json();
// //             const aiResponse = data.response;

// //             // Создаём элемент для ответа чат-бота
// //             const aiMessage = document.createElement("div");
// //             aiMessage.classList.add("chat-message", "ai");
// //             aiMessage.innerHTML = `
// //                 <span class="message-text">${aiResponse}</span>
// //                 <span class="message-time">${currentTime}</span>
// //             `;
// //             chatMessages.appendChild(aiMessage);
// //             chatMessages.scrollTop = chatMessages.scrollHeight;
// //         } catch (error) {
// //             console.error('Ошибка при отправке сообщения:', error);
// //             const errorMessage = document.createElement("div");
// //             errorMessage.classList.add("chat-message", "error");
// //             errorMessage.textContent = "Ошибка: не удалось получить ответ от чат-бота";
// //             chatMessages.appendChild(errorMessage);
// //             chatMessages.scrollTop = chatMessages.scrollHeight;
// //         }
// //     }
// // }