import { currentChatId } from '/chat/js/chatDialog.js';
import { agentId } from '/chat/js/chatList.js';

const ctxMenu = document.getElementById('messageContextMenu');
const ctxCopy = document.getElementById('ctxCopy');
const ctxDelete = document.getElementById('ctxDelete');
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

// обработчики кнопок меню
ctxCopy.addEventListener('click', () => {
    if (!ctxTarget) return hideContextMenu();
    const txt = ctxTarget.wrapper.querySelector('.message-text')?.textContent || '';
    navigator.clipboard.writeText(txt).then(
        () => showNotification('Скопировано'),
        () => showNotification('Не удалось скопировать', true)
    );
    hideContextMenu();
});

ctxDelete.addEventListener('click', async () => {
    if (!ctxTarget) return hideContextMenu();
    const { wrapper, message } = ctxTarget;
    if (!confirm('Удалить сообщение?')) return hideContextMenu();
    try {
        const resp = await fetch(`/api/chats/${currentChatId}/messages/${message.id}?agent_id=${agentId}`, {
            method: 'DELETE'
        });
        if (!resp.ok) throw new Error();
        wrapper.remove();
        showNotification('Сообщение удалено');
    } catch {
        showNotification('Ошибка при удалении', true);
    }
    hideContextMenu();
});

// прятать меню при клике вне
document.addEventListener('click', e => {
    if (!ctxMenu.contains(e.target)) hideContextMenu();
});