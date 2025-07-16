import { setSocialFilter, renderChats } from '/chat/js/chatList.js';

function toggleFilter() {
    const toggle = document.getElementById('filterToggle');
    toggle.classList.toggle('open');
}

function applySocialFilter(btn) {
    document.querySelectorAll(".filter-buttons .filter-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");

    if (btn.classList.contains("whatsapp")) setSocialFilter("whatsapp");
    else if (btn.classList.contains("instagram")) setSocialFilter("instagram");
    else if (btn.classList.contains("telegram")) setSocialFilter("telegram");
    else setSocialFilter("all");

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
    renderChats();
});
