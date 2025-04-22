let socket;

function connectWebSocket() {
  socket = new WebSocket(`ws://${window.location.host}/ws/chat`);

  socket.onopen = () => {
    console.log("WebSocket открыт");
  };

  socket.onmessage = (event) => {
    appendAiMessage(event.data);
  };

  socket.onclose = () => {
    console.log("WebSocket закрыт");
  };

  socket.onerror = (err) => {
    console.error("WebSocket ошибка:", err);
  };
}

function appendUserMessage(text) {
  const chatMessages = document.getElementById("chat-messages");
  const msg = document.createElement("div");
  msg.className = "chat-message user";
  msg.innerHTML = `
    <div class="message-text">${text}</div>
    <span class="message-time">${new Date().toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'})}</span>
  `;
  chatMessages.appendChild(msg);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function appendAiMessage(text) {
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

function sendMessage() {
  const input = document.getElementById("message-input");
  const text = input.value.trim();
  if (!text || socket.readyState !== WebSocket.OPEN) return;

  appendUserMessage(text);
  socket.send(JSON.stringify({ message: text }));
  input.value = "";
  input.style.height = 'auto'; // сброс авто‑размерения
}

window.addEventListener("load", () => {
  connectWebSocket();

  const input = document.getElementById("message-input");
  input.addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  });
});
