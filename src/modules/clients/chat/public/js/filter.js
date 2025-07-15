import { socialFilter, renderChats } from '/chat/js/chats.js';

let socialFilter = "all";

function toggleFilter() {
    const toggle = document.getElementById('filterToggle');
    toggle.classList.toggle('open');
}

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
