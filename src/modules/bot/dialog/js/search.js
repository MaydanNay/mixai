export function showSearchOverlay() {
    const mainChatList = document.getElementById("main-chat-list");
    const searchOverlay = document.getElementById("search-overlay");

    if (mainChatList.style.display !== "none") {
        mainChatList.style.display = "none";
    }
    searchOverlay.style.display = "flex";
}

export function hideSearchOverlayIfEmpty() {
    const searchInput = document.getElementById("search-input").value.trim();
    const mainChatList = document.getElementById("main-chat-list");
    const searchOverlay = document.getElementById("search-overlay");

    if (!searchInput) {
        if (searchOverlay.style.display !== "none") {
            searchOverlay.style.display = "none";
        }
        mainChatList.style.display = "block";
    }
}

export function handleSearchInput() {
    const searchInput = document.getElementById("search-input").value.toLowerCase();
    const searchResults = document.getElementById("search-results");

    // Очистить результаты поиска
    searchResults.innerHTML = "";

    // Список всех чатов
    const chats = [
        { name: "Назерке", message: "У вас нет подключенных AI-сотрудников", avatar: "avatar1.png" },
        { name: "Асель", message: "Как дела?", avatar: "avatar2.png" },
        { name: "Бекжан", message: "Привет, нужно обсудить проект!", avatar: "avatar3.png" },
    ];

    // Фильтрация чатов
    const filteredChats = chats.filter(
        chat =>
            chat.name.toLowerCase().includes(searchInput) ||
            chat.message.toLowerCase().includes(searchInput)
    );

    // Если результаты есть
    if (filteredChats.length > 0) {
        filteredChats.forEach(chat => {
            const chatItem = document.createElement("div");
            chatItem.classList.add("chat-item");
            chatItem.innerHTML = `
                <img src="${chat.avatar}" alt="Avatar" class="chat-avatar">
                <div class="chat-details">
                    <p class="chat-name">${chat.name}</p>
                    <p class="chat-message">${chat.message}</p>
                </div>
            `;
            searchResults.appendChild(chatItem);
        });
    } else {
        // Если результатов нет
        const noResults = document.createElement("p");
        noResults.textContent = "Ничего не найдено";
        noResults.classList.add("no-results");
        searchResults.appendChild(noResults);
    }
}
