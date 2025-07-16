import { iconMap } from '/chat/js/iconMap.js';
import { navigateToChat } from '/chat/js/chatDialog.js';

const mainChatList = document.getElementById('main-chat-list');

export let chatsData = window.initialChats || [];
let _socialFilter = 'all';
export const agentId = window.agentId;

export function getSocialFilter() {
    return _socialFilter;
}

export function setSocialFilter(val) {
    _socialFilter = val;
}

export function renderChats() {
    mainChatList.innerHTML = "";

    // Отфильтруем chatsData по socialFilter
    const filtered = chatsData.filter(chat => {
        const filter = getSocialFilter();
        switch (filter) {
            case "whatsapp": return chat.service === "whatsapp_business_account";
            case "instagram": return chat.service === "instagram";
            case "telegram": return chat.service === "telegram";
            default: return true;
        }
    });

    // рендерим отфильтрованный массив
    filtered.forEach(chat => {
        const lastMsg = chat.last_message || "Нет сообщений";
        const lastTime = chat.last_time ? new Date(chat.last_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : "";
        
        const el = document.createElement("div");
        el.className = `chat-item${chat.unread ? " unread" : ""}`;
        el.dataset.customerId = chat.customer_id;
        el.onclick = () => navigateToChat(chat.customer_id, chat.customer_name, chat.customer_avatar, chat.service);
        
        const socialIconSrc = iconMap[chat.service] || '';
        el.innerHTML = `
            <div class="avatar-wrapper-chat">
                <img src="${chat.customer_avatar}" alt="Avatar" class="chat-avatar">
                <img class="social-icon" src="${socialIconSrc}" alt="Social Icon" style="display: ${socialIconSrc ? 'block' : 'none'}">
            </div>
            <div class="chat-details">
                <p class="chat-name">${chat.customer_name}</p>
                <p class="chat-message">${lastMsg}</p>
            </div>
            <div class="chat-time">${lastTime}</div>
        `;
        mainChatList.appendChild(el);
    });
}

// Функция для загрузки свежих данных
export async function fetchChats() {
    try {
        const resp = await fetch(`/api/chats?agent_id=${agentId}`);
        if (!resp.ok) throw new Error("Не удалось получить чаты");

        const data = await resp.json();
        chatsData.length = 0;
        chatsData.push(...data);
        renderChats();
    } catch (err) {
        console.error(err)
        showNotification("Ошибка обновления списка чатов");
    }
}