import { chatsData } from '/chat/js/chatList.js';
import { navigateToChat } from '/chat/js/chatDialog.js';
import { iconMap } from '/chat/js/iconMap.js';

const mainList = document.getElementById("main-chat-list");
const overlay = document.getElementById("search-overlay");
const searchInput = document.getElementById("search-input");
const resultsBlock = document.getElementById("search-results");

// Показывает оверлей поиска
function showSearchOverlay() {
    overlay.classList.remove("hidden");
    mainList.classList.add("hidden");
}

function hideSearchOverlay() {
    overlay.classList.add("hidden");
    mainList.classList.remove("hidden");
    resultsBlock.innerHTML = "";
}

// Скрывает оверлей поиска, если нет текста
function hideSearchOverlayIfEmpty() {
    if (!searchInput.value.trim()) {
        hideSearchOverlay();
    }
}

// Фильтр чатов по имени
function handleSearchInput() {
    const query = searchInput.value.trim().toLowerCase();
    if (!query) {
        hideSearchOverlay();
        return;
    }

    // Показываем, если текст начали вводить
    showSearchOverlay();
    resultsBlock.innerHTML = "";

    const matches = chatsData.filter(c => {
        const name = (c.customer_name || "").toLowerCase();
        const msg = (c.last_message || "").toLowerCase();
        return name.includes(query) || msg.includes(query);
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
            resultsBlock.appendChild(el);
        });
    } else {
        const p = document.createElement("p");
        p.textContent = "Ничего не найдено";
        p.classList.add("no-results");
        resultsBlock.appendChild(p);
    }
}

// Добавление обработчиков событий
document.addEventListener('DOMContentLoaded', () => {
    // Показывать оверлей только если уже есть текст
    searchInput.addEventListener('focus', () => {
        if (searchInput.value.trim()) {
            showSearchOverlay();
            handleSearchInput();
        }
    });

    searchInput.addEventListener('input', handleSearchInput);

    // При blur с задержкой, чтобы успеть кликнуть по результату
    searchInput.addEventListener('blur', () => {
        setTimeout(hideSearchOverlayIfEmpty, 150);
    });

    // Сброс по Esc
    searchInput.addEventListener('keydown', e => {
        if (e.key === 'Escape') {
            searchInput.value = '';
            hideSearchOverlay();
        }
    });
});