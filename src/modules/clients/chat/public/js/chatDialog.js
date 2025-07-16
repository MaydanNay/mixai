import { iconMap } from '/chat/js/iconMap.js';
import { appendMessage } from '/chat/js/messageRenderer.js';
import { startTimer, stopTimer, enableManualMode } from '/chat/js/manualResponse.js';
import { agentId, fetchChats } from '/chat/js/chatList.js';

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

export let currentChatId = null;
export let currentChatService = null;
export let currentCustomerAvatar = null;


// Функция кнопки назад в список всех чатов
export async function backToChatList() {
    currentChatId = null;
    mainChatList.classList.remove('hidden');
    chatDialog.classList.add('hidden');
    filterWrapper.classList.remove('hidden');
    searchContainer.classList.remove('hidden');
    bottomNav.classList.remove('hidden');
    chatMessages.innerHTML = '';
    await fetchChats();

    chatMenuButton.style.display = 'none';
    chatMenu.classList.add('hidden');
}

// Функция для открытие чата
export function openChat() {
    mainChatList.classList.add('hidden');
    chatDialog.classList.remove('hidden');
    bottomNav.classList.add('hidden');
    filterWrapper.classList.add('hidden');
    searchContainer.classList.add('hidden');
    searchOverlay.classList.add('hidden');

    chatMenuButton.style.display = 'inline-block';
    chatMenu.classList.add('hidden');

    const backButton = document.getElementById('backButton');
    if (backButton) backButton.addEventListener('click', () => {
        console.log("Back button clicked");
        backToChatList();
    });
}

// Функция перехода в чат и загрузка истории
export async function navigateToChat(customerId, customerName, customerAvatar, service) {
    currentChatId = customerId;
    currentChatService = service;
    currentCustomerAvatar = customerAvatar;

    openChat();

    chatMessages.innerHTML = "";
    chatTitle.textContent = customerName;
    dialogAvatar.src = customerAvatar;

    if (iconMap[service]) {
        socialIcon.src = iconMap[service];
        socialIcon.style.display = 'block';
    } else {
        socialIcon.src = '';
        socialIcon.style.display = 'none';
    }

    // Снимаем статус "Непрочитано"
    const chatItem = document.querySelector(`.chat-item[data-customer-id="${customerId}"]`);
    if (chatItem) chatItem.classList.remove("unread");

    try {
        const resp = await fetch(`/${service}/${customerId}/messages?agent_id=${agentId}`);
        if (!resp.ok) throw new Error();

        const data = await resp.json();
        data.history.forEach(msg => appendMessage(msg.message, msg.role, msg.created_at));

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
                    timerCountdown.textContent = "навсегда";
                    stopTimer();
                }
        } else {
            chatInputContainer.classList.add('hidden');
            toggleContainer.classList.remove('hidden');
            manualResponseTimer.classList.add('hidden');
            manualResponseBtn.classList.remove('hidden');
        }
    } catch (err) {
        console.error("Ошибка загрузки истории:", err);
        showNotification("Не удалось загрузить файлы");
        chatInputContainer.classList.add('hidden');
        manualResponseBtn.classList.remove('hidden');
        manualResponseTimer.classList.add('hidden');
        toggleContainer.classList.remove('hidden');
        throw err;
    }
    enableManualMode(currentChatId, agentId);
}

// Функция для очистки истории диалога
export async function clearHistory() {
    if (!currentChatId) return;
    if (!confirm("Очистить историю диалога?")) return;

    try {
        const resp = await fetch(`/api/chats/${currentChatId}/clear?agent_id=${agentId}`, {
            method: 'POST'
        });
        if (!resp.ok) throw new Error();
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

    try {
        const resp = await fetch(`/api/chats/${currentChatId}?agent_id=${agentId}`, {
            method: 'DELETE'
        });
        if (!resp.ok) throw new Error();
        await backToChatList();
        showNotification("Чат удалён");
    } catch {
        showNotification("Ошибка при удалении чата", true);
    } finally {
        chatMenu.classList.add('hidden');
    }
}