export let socket;

function connectWebSocket() {
    const protocol = location.protocol === 'https:' ? 'wss://' : 'ws://';
    socket = new WebSocket(protocol + location.host + '/ws/chat');
    socket.onopen = () => console.log("WebSocket открыт");
    socket.onmessage = (event) => {
        const msg = JSON.parse(event.data);
        if (msg.error) {
            appendErrorMessage(msg.error);
            return;
        }
        if (msg.text_response) {
            appendAiMessage(msg.text_response);
        }
        if (msg.image_response) {
            appendAiImage(msg.image_response);
        }
    };
    socket.onclose = () => {
        console.log("WebSocket закрыт");
        setTimeout(connectWebSocket, 1000);
    };
    socket.onerror = (err) => console.error("WebSocket ошибка:", err);
}

export function appendAiMessage(text) {
    const chatMessages = document.getElementById("chat-messages");
    const msg = document.createElement("div");
    msg.className = "chat-message ai";
    msg.innerHTML = `
        <div class="message-text">${text}</div>
        <span class="message-time">${new Date().toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'})}</span>
    `;
    chatMessages.appendChild(msg);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

export function appendAiImage(url) {
    const chatMessages = document.getElementById("chat-messages");
    const msg = document.createElement("div");
    msg.className = "chat-message ai image";
    msg.innerHTML = `
        <div class="image-time-container">
            <img src="${url}" alt="AI Image" class="message-image"/>
            <div class="message-time">${new Date().toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'})}</div>
        </div>
    `;
    chatMessages.appendChild(msg);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

export function appendErrorMessage(text) {
    const chatMessages = document.getElementById("chat-messages");
    const msg = document.createElement("div");
    msg.className = "chat-message error";
    msg.textContent = text;
    chatMessages.appendChild(msg);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

export async function sendMessage(text, attachments = []) {
    if (!text && attachments.length === 0 || socket.readyState !== WebSocket.OPEN) return;
    
    const chatMessages = document.getElementById("chat-messages");
    const msg = document.createElement("div");
    msg.className = "chat-message user";
    msg.innerHTML = `
        <div class="message-text">${text}</div>
        <span class="message-time">${new Date().toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'})}</span>
    `;
    chatMessages.appendChild(msg);
    chatMessages.scrollTop = chatMessages.scrollHeight;

    socket.send(JSON.stringify({ message: text, attachments }));
}

window.addEventListener("load", connectWebSocket);