import { iconMap } from '/chat/js/iconMap.js';
import { appendMessage } from '/chat/js/messageRenderer.js';
import { startTimer, stopTimer, enableManualMode, setTimerPrefix } from '/chat/js/manualResponse.js';
import { businessId, fetchChats, role } from '/chat/js/chatList.js';

const mainChatList = document.getElementById('main-chat-list');
const chatDialog = document.getElementById('chat-dialog');
const chatMessages = document.getElementById('chat-messages');
const chatTitle = document.getElementById('chat-title');
const dialogAvatar = document.getElementById('dialog-avatar');
const filterWrapper = document.querySelector('.filter-wrapper');
const searchContainer= document.querySelector('.search-container');
const searchOverlay = document.getElementById('search-overlay');
const bottomNav = document.getElementById('bottomNav');
const socialIcon = document.getElementById('social-icon');
const chatMenuButton = document.getElementById('chatMenuButton');
const chatMenu = document.getElementById('chatMenu');
const chatInputContainer = document.querySelector('.chat-input-container');
const toggleContainer = document.querySelector('.ai-toggle-container');
const manualResponseTimer = document.getElementById('manual-response-timer');
const manualResponseBtn = document.getElementById('manual-response-btn');
const timerCountdown = document.getElementById('timer-countdown');
const mainHeader = document.getElementById('mainHeader') || document.querySelector('.header');

export let currentChatId = null;
export let currentChatService = null;
export let currentCustomerAvatar = null;

// Получаем префикс маршрута по роли: если роль business - все запросы идут под /business
function routePrefix() {
    return (role === 'business') ? '/business' : '';
}

export function getCurrentChatId() {
    return currentChatId;
}

if (typeof window !== 'undefined') {
    window.getCurrentChatId = getCurrentChatId;
}

// Функция кнопки назад в список всех чатов
export async function backToChatList() {
    await fetchChats();

    // // Гарантируем, что чат, который только что был открыт, не будет помечен как непрочитанный
    // if (currentChatId) {
    //     try {
    //         const existingItem = document.querySelector(`.chat-item[data-customer-id="${currentChatId}"]`);
    //         if (existingItem) existingItem.classList.remove('unread');
    //     } catch (e) { /* ignore */ }
    // }
    mainChatList.classList.remove('hidden');
    chatDialog.classList.add('hidden');
    filterWrapper.classList.remove('hidden');
    searchContainer.classList.remove('hidden');
    bottomNav.classList.remove('hidden');
    chatMessages.innerHTML = '';
    chatMenuButton.style.display = 'none';
    chatMenu.classList.add('hidden');
    if (mainHeader) mainHeader.classList.remove('hidden');

    const chatDialogEl = document.getElementById('chat-dialog');
    if (chatDialogEl) delete chatDialogEl.dataset.currentCustomerId;
    
    currentChatId = null;
    currentChatService = null;
    currentCustomerAvatar = null;
}

// Функция для открытие чата
export function openChat() {
    if (mainHeader) mainHeader.classList.add('hidden');
    mainChatList.classList.add('hidden');
    chatDialog.classList.remove('hidden');
    bottomNav.classList.add('hidden');
    filterWrapper.classList.add('hidden');
    searchContainer.classList.add('hidden');
    searchOverlay.classList.add('hidden');
    chatMenuButton.style.display = 'inline-block';
    chatMenu.classList.add('hidden');
}

// Функция перехода в чат и загрузка истории
export async function navigateToChat(customerId, customerName, customerAvatar, service) {
    currentChatId = customerId;
    const chatDialogEl = document.getElementById('chat-dialog');
    if (chatDialogEl) chatDialogEl.dataset.currentCustomerId = String(customerId);

    currentChatService = service;
    currentCustomerAvatar = customerAvatar;
    openChat();
    chatMessages.innerHTML = '';
    chatTitle.textContent = customerName;
    dialogAvatar.src = customerAvatar;

    if (iconMap[service]) {
        socialIcon.src = iconMap[service];
        socialIcon.style.display = 'block';
    } else {
        socialIcon.src = '';
        socialIcon.style.display = 'none';
    }

    // try {
    //     // Сразу убираем состояние "непрочитано" для открытого чата
    //     const existingItem = document.querySelector(`.chat-item[data-customer-id="${customerId}"]`);
    //     (async () => {
    //         try {
    //             const markUrl = `${routePrefix()}/api/chats/${encodeURIComponent(customerId)}/mark_read`;
    //             const resp = await fetch(markUrl, { method: 'POST', credentials: 'same-origin' });

    //             if (!resp.ok) {
    //                 const txt = await resp.text().catch(()=>'<no body>');
    //                 console.error('mark_read failed', resp.status, txt);
    //                 showNotification('Не удалось пометить чат прочитанным');
    //             } else {
    //                 if (existingItem) existingItem.classList.remove('unread');
    //                 try { fetchChats(); } catch (e) { console.warn('fetchChats failed', e); }
    //             }
    //         } catch (err) {
    //             console.error('mark_read network error', err);
    //             showNotification('Сеть: не удалось пометить чат прочитанным');
    //         }
    //     })();
    // } catch (e) { /* ignore */ }

    const prefix = routePrefix();
    const url = `${prefix}/${service}/${customerId}/messages`;

    try {
        const resp = await fetch(url);
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);

        const data = await resp.json();
        const history = data.history || [];
        history.forEach(msg => appendMessage(msg.message, msg.role, msg.created_at));

        // // Пометить чат как прочитанный на сервере
        // try {
        //     const markUrl = `${routePrefix()}/api/chats/${encodeURIComponent(customerId)}/mark_read`;
        //     fetch(markUrl, { 
        //         method: 'POST', 
        //         credentials: 'same-origin' 
        //     })
        //     .then(async resp => {
        //         if (!resp.ok) {
        //             const text = await resp.text().catch(()=>'<no body>');
        //             console.error('mark_read failed', resp.status, text);
        //             showNotification('Не удалось пометить чат прочитанным');
        //             return;
        //         }
        //         try { fetchChats(); } catch(e){ console.warn('fetchChats failed', e); }
        //     })
        //     .catch(err => {
        //         console.error('mark_read network error', err);
        //         showNotification('Сеть: не удалось пометить прочитанным');
        //     });
        // } catch (e) {
        //     console.warn('mark_read call failed', e);
        // }

        // Если чат с агентом
        if ((service || '').toLowerCase() === 'agent') {
            chatInputContainer.classList.remove('hidden');
            toggleContainer.classList.add('hidden');
            manualResponseTimer.classList.add('hidden');
            manualResponseBtn.classList.add('hidden');

            setTimerPrefix(true);
            timerCountdown.textContent = "";
            stopTimer();

            enableManualMode(currentChatId, service);
            try { fetchChats(); } catch (e) { console.warn('fetchChats failed', e); }

            return;
        }

        // Ручной ответ
        if (data.manual_response) {
            if (data.expires_at) {
                const expiresAt = new Date(data.expires_at * 1000);
                const now = new Date();
                if (expiresAt > now) {
                    chatInputContainer.classList.remove('hidden');
                    toggleContainer.classList.add('hidden');
                    manualResponseTimer.classList.remove('hidden');
                    manualResponseBtn.classList.add('hidden');
                    setTimerPrefix(false);
                    startTimer(expiresAt, chatInputContainer, manualResponseBtn, manualResponseTimer, timerCountdown);
                } else {
                    chatInputContainer.classList.add('hidden');
                    toggleContainer.classList.remove('hidden');
                    manualResponseTimer.classList.add('hidden');
                    manualResponseBtn.classList.remove('hidden');
                }
            } else {
                    chatInputContainer.classList.remove('hidden');
                    toggleContainer.classList.add('hidden');
                    manualResponseTimer.classList.remove('hidden');
                    manualResponseBtn.classList.add('hidden');
                    setTimerPrefix(true);
                    if (timerCountdown) timerCountdown.textContent = "";
                    stopTimer();
                }
        } else {
            chatInputContainer.classList.add('hidden');
            toggleContainer.classList.remove('hidden');
            manualResponseTimer.classList.add('hidden');
            manualResponseBtn.classList.remove('hidden');
        }
        enableManualMode(currentChatId, service);
        try { fetchChats(); } catch (e) { console.warn('fetchChats after open chat failed', e); }
    } catch (err) {
        console.error("Ошибка загрузки истории:", err);
        showNotification("Не удалось загрузить файлы");
        chatInputContainer.classList.add('hidden');
        manualResponseBtn.classList.remove('hidden');
        manualResponseTimer.classList.add('hidden');
        toggleContainer.classList.remove('hidden');
        return;
    }
    enableManualMode(currentChatId, service);
}

// Функция для очистки истории диалога
export async function clearHistory() {
    if (!currentChatId) return;
    if (!confirm("Очистить историю диалога?")) return;

    const prefix = routePrefix();
    const url = `${prefix}/api/chats/${currentChatId}/clear`;

    try {
        const resp = await fetch(url, {
            method: 'POST'
        });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        chatMessages.innerHTML = '';
        showNotification("История очищена");
    } catch {
        showNotification("Ошибка при очистке истории", true);
    } finally {
        chatMenu.classList.add('hidden');
    }
}

// Функция для удаления диалога
export async function deleteChat() {
    if (!currentChatId) return;
    if (!confirm("Удалить чат с этим контактом?")) return;

    const prefix = routePrefix();
    const url = `${prefix}/api/chats/${currentChatId}`;

    try {
        const resp = await fetch(url, {
            method: 'DELETE'
        });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        await backToChatList();
        showNotification("Чат удалён");
    } catch {
        showNotification("Ошибка при удалении чата", true);
    } finally {
        chatMenu.classList.add('hidden');
    }
}