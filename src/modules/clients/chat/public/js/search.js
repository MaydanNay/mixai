import { chatsData, navigateToChat } from '/chat/js/chats.js';
import { iconMap } from '/chat/js/iconMap.js';

// Показывает оверлей поиска
// function showSearchOverlay() {
//     document.getElementById("main-chat-list").style.display = "none";
//     document.getElementById("search-overlay").style.display = "flex";
// }
function showSearchOverlay() {
    document.getElementById("main-chat-list").classList.add("hidden");
    document.getElementById("search-overlay").classList.remove("hidden");
}

// Скрывает оверлей поиска, если нет текста
// function hideSearchOverlayIfEmpty() {
//     const val = document.getElementById("search-input").value.trim();
//     if (!val) {
//         document.getElementById("search-overlay").style.display = "none";
//         document.getElementById("main-chat-list").style.display = "block";
//     }
// }

function hideSearchOverlayIfEmpty() {
    const val = document.getElementById("search-input").value.trim();
    if (!val) {
        document.getElementById("search-overlay").classList.add("hidden");
        document.getElementById("main-chat-list").classList.remove("hidden");
    }
}

// Фильтр чатов по имени
function handleSearchInput() {
    console.log("handleSearchInput вызван");
    const searchInput = document.getElementById("search-input").value.toLowerCase();
    const searchResults = document.getElementById("search-results");
    console.log("searchInput:", searchInput);
    searchResults.innerHTML = "";

    const matches = chatsData.filter(c => c.customer_name.toLowerCase().includes(searchInput));
    console.log("matches:", matches);
    if (matches.length) {
        matches.forEach(chat => {
            const el = document.createElement("div");
            el.classList.add("chat-item");
            el.dataset.customerId = chat.customer_id;
            // el.setAttribute("data-customer-id", chat.customer_id);
            el.onclick = () => navigateToChat(chat.customer_id, chat.customer_name, chat.customer_avatar, chat.service);
            const socialIconSrc = iconMap[chat.service] || '';
            el.innerHTML = `
                <div class="avatar-wrapper-chat">
                    <img src="${chat.customer_avatar}" alt="Avatar" class="chat-avatar">
                    <img class="social-icon" src="${socialIconSrc}" alt="Social Icon" style="display: ${socialIconSrc ? 'block' : 'none'}">
                </div>
                <div class="chat-details">
                    <p class="chat-name">${chat.customer_name}</p>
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
    searchInput.addEventListener('blur', hideSearchOverlayIfEmpty);
});