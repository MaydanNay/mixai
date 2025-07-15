import { chatsData, navigateToChat } from '/chat/js/chats.js';
import { iconMap } from '/chat/js/iconMap.js';

// Показывает оверлей поиска
function showSearchOverlay() {
    document.getElementById("main-chat-list").classList.add("hidden");
    document.getElementById("search-overlay").classList.remove("hidden");
}

// Скрывает оверлей поиска, если нет текста
function hideSearchOverlayIfEmpty() {
    const val = document.getElementById("search-input").value.trim();
    if (!val) {
        document.getElementById("search-overlay").classList.add("hidden");
        document.getElementById("main-chat-list").classList.remove("hidden");
    }
}

// Фильтр чатов по имени
function handleSearchInput() {
    const searchInput = document.getElementById("search-input").value.toLowerCase();
    const searchResults = document.getElementById("search-results");
    searchResults.innerHTML = "";

    const matches = chatsData.filter(c => {
        const name = (c.customer_name || "").toLowerCase();
        const msg = (c.last_message || "").toLowerCase();
        return name.includes(searchInput) || msg.includes(searchInput);
    });
    console.log("matches:", matches);

    if (matches.length) {
        matches.forEach(chat => {
            const el = document.createElement("div");
            el.classList.add("chat-item");
            el.dataset.customerId = chat.customer_id;
            el.onclick = () => navigateToChat(
                chat.customer_id, 
                chat.customer_name, 
                chat.customer_avatar, 
                chat.service
            );
            const socialIconSrc = iconMap[chat.service] || '';

            el.innerHTML = `
                <div class="avatar-wrapper-chat">
                    <img src="${chat.customer_avatar}" alt="Avatar" class="chat-avatar">
                    <img class="social-icon" src="${socialIconSrc}" alt="Social Icon" style="display: ${socialIconSrc ? 'block' : 'none'}">
                </div>
                <div class="chat-details">
                    <p class="chat-name">${chat.customer_name || "Без имени"}</p>
                    <p class="chat-message">${chat.last_message || "Нет сообщений"}</p>
                </div>
            `;
            searchResults.appendChild(el);
        });
    } else {
        const p = document.createElement("p");
        p.textContent = "Ничего не найдено";
        p.classList.add("no-results");
        searchResults.appendChild(p);
    }
}

// Добавление обработчиков событий
document.addEventListener('DOMContentLoaded', () => {
    const searchInput = document.getElementById('search-input');
    searchInput.addEventListener('focus', showSearchOverlay);
    searchInput.addEventListener('input', handleSearchInput);
    searchInput.addEventListener('blur', () => {
        setTimeout(hideSearchOverlayIfEmpty, 150);
    });
});