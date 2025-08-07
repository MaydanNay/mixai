function toggleFilter() {
    const toggle = document.getElementById('filterToggle');
    toggle.classList.toggle('open');
}

document.addEventListener("DOMContentLoaded", () => {
    // навешиваем клик на заголовок фильтра
    const header = document.querySelector('.filter-header');
    if (header) header.addEventListener('click', toggleFilter);
});
