import { setSocialFilter, renderChats } from '/chat/js/chats.js';

function toggleFilter() {
    const toggle = document.getElementById('filterToggle');
    toggle.classList.toggle('open');
}

function applySocialFilter(btn) {
    document.querySelectorAll(".filter-buttons .filter-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");

    if (btn.classList.contains("whatsapp")) setSocialFilter = "whatsapp";
    else if (btn.classList.contains("instagram")) setSocialFilter = "instagram";
    else if (btn.classList.contains("telegram")) setSocialFilter = "telegram";
    else setSocialFilter = "all";

    renderChats();
}

document.addEventListener("DOMContentLoaded", () => {
    // навешиваем клик на заголовок фильтра
    const header = document.querySelector('.filter-header');
    if (header) header.addEventListener('click', toggleFilter);

    // кнопки соцсетей
    document.querySelectorAll(".filter-buttons .filter-btn").forEach(btn => {
        btn.addEventListener("click", () => applySocialFilter(btn));
    });

    // // Обработка фильтра соцсетей
    // document.querySelectorAll(".filter-buttons .filter-btn").forEach(btn => {
    //     btn.addEventListener("click", () => {
    //         // убираем active у всех, ставим на кликнутой
    //         document.querySelectorAll(".filter-buttons .filter-btn").forEach(b => b.classList.remove("active"));
    //         btn.classList.add("active");

    //         // определяем новый фильтр по классу кнопки
    //         if (btn.classList.contains("whatsapp")) socialFilter = "whatsapp";
    //         else if (btn.classList.contains("instagram")) socialFilter = "instagram";
    //         else if (btn.classList.contains("telegram")) socialFilter = "telegram";
    //         else socialFilter = "all";

    //         // заново рендерим список
    //         renderChats();
    //     });
    // });
    // первый рендер
    renderChats();
});
