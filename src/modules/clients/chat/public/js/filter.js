function toggleFilter() {
    const toggle = document.getElementById('filterToggle');
    toggle.classList.toggle('open');
}

function renderChats() {
    const list = document.getElementById("main-chat-list");
    list.innerHTML = "";

    // отфильтруем chatsData по socialFilter
    const filtered = chatsData.filter(chat => {
        switch (socialFilter) {
            case "whatsapp":
                return chat.service === "whatsapp_business_account";
            case "instagram":
                return chat.service === "instagram";
            case "telegram":
                return chat.service === "telegram";
            case "all":
            default:
                return true;
        }
    });

    // рендерим отфильтрованный массив
    filtered.forEach(chat => {
        const lastMsg = chat.last_message || "Нет сообщений";
        const lastTime = chat.last_time 
            ? new Date(chat.last_time)
                .toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
            : "";
        const el = document.createElement("div");
        el.className = `chat-item${chat.unread ? " unread" : ""}`;
        el.dataset.customerId = chat.customer_id;
        el.onclick = () => navigateToChat(chat.customer_id, chat.customer_name, chat.customer_avatar, chat.service);
        const socialIconSrc = iconMap[chat.service] || '';
        el.innerHTML = `
            <div class="avatar-wrapper-chat">
                <img src="${chat.customer_avatar}" alt="Avatar" class="chat-avatar">
                <img class="social-icon" src="${socialIconSrc}" alt="Social Icon" style="display: ${socialIconSrc ? 'block' : 'none'}">
            </div>
            <div class="chat-details">
                <p class="chat-name">${chat.customer_name}</p>
                <p class="chat-message">${lastMsg}</p>
            </div>
            <div class="chat-time">${lastTime}</div>
        `;
        list.appendChild(el);
    });
}

let socialFilter = "all";

document.addEventListener("DOMContentLoaded", () => {
    // Обработка фильтра соцсетей
    document.querySelectorAll(".filter-buttons .filter-btn").forEach(btn => {
        btn.addEventListener("click", () => {
            // убираем active у всех, ставим на кликнутой
            document.querySelectorAll(".filter-buttons .filter-btn")
                .forEach(b => b.classList.remove("active"));
            btn.classList.add("active");

            // определяем новый фильтр по классу кнопки
            if (btn.classList.contains("whatsapp")) socialFilter = "whatsapp";
            else if (btn.classList.contains("instagram")) socialFilter = "instagram";
            else if (btn.classList.contains("telegram")) socialFilter = "telegram";
            else socialFilter = "all";

            // заново рендерим список
            renderChats();
        });
    });
    // первый рендер
    renderChats();
});
