const ctxMenu = document.getElementById('messageContextMenu');
const ctxCopy = document.getElementById('ctxCopy');

let ctxTarget = null;

export function showContextMenu(x, y, wrapper, message) {
    ctxTarget = { wrapper, message };
    ctxMenu.style.top  = y + 'px';
    ctxMenu.style.left = x + 'px';
    ctxMenu.classList.remove('hidden');
}

export function hideContextMenu() {
    ctxMenu.classList.add('hidden');
    ctxTarget = null;
}

// Обработчики кнопок меню
ctxCopy.addEventListener('click', () => {
    if (!ctxTarget) return hideContextMenu();
    const txt = ctxTarget.wrapper.querySelector('.message-text')?.textContent || '';
    navigator.clipboard.writeText(txt).then(
        () => showNotification('Скопировано'),
        () => showNotification('Не удалось скопировать', true)
    );
    hideContextMenu();
});

// Прятать меню при клике вне
document.addEventListener('click', e => {
    if (!ctxMenu.contains(e.target)) hideContextMenu();
});