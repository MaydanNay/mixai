// let socket;

// function connectWebSocket() {
//     socket = new WebSocket(
//         (location.protocol === 'https:' ? 'wss://' : 'ws://')
//         + location.host
//         + '/ws/chat'
//     );
//     socket.onopen = () => console.log("WebSocket открыт");
//     socket.onmessage = (event) => {
//         const msg = JSON.parse(event.data);
//         if (msg.error) {
//             appendErrorMessage(msg.error);
//             return;
//         }

//         // Сначала текст (если есть)
//         if (msg.text_response) {
//             appendAiMessage(msg.text_response);
//         }

//         // Потом изображение (если есть)
//         if (msg.image_response) {
//             appendAiImage(msg.image_response);
//         }
//     };

//     socket.onclose = () => console.log("WebSocket закрыт");
//     socket.onerror = (err) => console.error("WebSocket ошибка:", err);
// }

// function resizeInput(element) {
//     element.style.height = "auto";
//     element.style.height = element.scrollHeight + "px";
// }

// function appendAiMessage(text) {
//     const chatMessages = document.getElementById("chat-messages");
//     const msg = document.createElement("div");
//     msg.className = "chat-message ai";
//     msg.innerHTML = `
//         <div class="message-text">${text}</div>
//         <span class="message-time">${new Date().toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'})}</span>
//     `;
//     chatMessages.appendChild(msg);
//     chatMessages.scrollTop = chatMessages.scrollHeight;
// }

// function appendAiImage(url) {
//     const chatMessages = document.getElementById("chat-messages");
//     const msg = document.createElement("div");
//      msg.className = "chat-message ai";
//      msg.className = "chat-message ai image";  // <-- добавили класс image
//     msg.innerHTML = `
//         <div class="image-time-container">
//             <img src="${url}" alt="AI Image" class="message-image"/>
//             <div class="message-time">${new Date().toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'})}</div>
//         </div>
//     `;
//     chatMessages.appendChild(msg);
//     chatMessages.scrollTop = chatMessages.scrollHeight;
// }


// function appendErrorMessage(text) {
//     const chatMessages = document.getElementById("chat-messages");
//     const msg = document.createElement("div");
//     msg.className = "chat-message error";
//     msg.textContent = text;
//     chatMessages.appendChild(msg);
//     chatMessages.scrollTop = chatMessages.scrollHeight;
// }

// function sendMessage() {
//     const input = document.getElementById("message-input");
//     const text = input.value.trim();
//     if (!text || socket.readyState !== WebSocket.OPEN) return;

//     const chatMessages = document.getElementById("chat-messages");
//     const msg = document.createElement("div");
//     msg.className = "chat-message user";
//     msg.innerHTML = `
//         <div class="message-text">${text}</div>
//         <span class="message-time">${new Date().toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'})}</span>
//     `;
//     chatMessages.appendChild(msg);
//     chatMessages.scrollTop = chatMessages.scrollHeight;

//     socket.send(JSON.stringify({ message: text }));
//     input.value = "";
//     input.style.height = "auto";
// }

// window.addEventListener("load", () => {
//     connectWebSocket();
//     const input = document.getElementById("message-input");
//     input.addEventListener("keydown", (e) => {
//         if (e.key === "Enter" && !e.shiftKey) {
//             e.preventDefault();
//             sendMessage();
//         }
//     });
// });











// // import { sendMessage, resizeInput } from '/chat/js/chat.js';

// // let socket;

// // function connectWebSocket() {
// //     socket = new WebSocket('ws://localhost:8000/ws/chat');
// //     socket.onopen = () => console.log("WebSocket открыт");
// //     socket.onmessage = (event) => {
// //         const msg = JSON.parse(event.data);
// //         const chatMessages = document.getElementById("chat-messages");
// //         const currentTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

// //         if (msg.error) {
// //             const errorMessage = document.createElement("div");
// //             errorMessage.classList.add("chat-message", "error");
// //             errorMessage.textContent = msg.error;
// //             chatMessages.appendChild(errorMessage);
// //             chatMessages.scrollTop = chatMessages.scrollHeight;
// //             return;
// //         }

// //         if (msg.text_response) {
// //             const aiMessage = document.createElement("div");
// //             aiMessage.classList.add("chat-message", "ai");
// //             aiMessage.innerHTML = `
// //                 <span class="message-text">${msg.text_response}</span>
// //                 <span class="message-time">${currentTime}</span>
// //             `;
// //             chatMessages.appendChild(aiMessage);
// //         }

// //         if (msg.image_response) {
// //             const aiMessage = document.createElement("div");
// //             aiMessage.classList.add("chat-message", "ai", "image");
// //             aiMessage.innerHTML = `
// //                 <div class="image-time-container">
// //                     <img src="${msg.image_response}" alt="AI Image" class="message-image"/>
// //                     <span class="message-time">${currentTime}</span>
// //                 </div>
// //             `;
// //             chatMessages.appendChild(aiMessage);
// //         }

// //         chatMessages.scrollTop = chatMessages.scrollHeight;
// //     };
// //     socket.onclose = () => console.log("WebSocket закрыт");
// //     socket.onerror = (err) => console.error("WebSocket ошибка:", err.message || err);
// // }

// // window.addEventListener("load", () => {
// //     connectWebSocket();
// //     const input = document.getElementById("message-input");
// //     input.addEventListener("keydown", (e) => {
// //         if (e.key === "Enter" && !e.shiftKey) {
// //             e.preventDefault();
// //             sendMessage();
// //         }
// //     });
// // });



