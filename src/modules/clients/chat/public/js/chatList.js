import { iconMap } from '/chat/js/iconMap.js';
import { navigateToChat } from '/chat/js/chatDialog.js';

export let chatsData = window.initialChats || [];
export const businessId = (typeof window !== 'undefined' && window.businessId) ? window.businessId : '';
export const role = (typeof window !== 'undefined' && window.role) ? window.role : '';
let _socialFilter = 'all';

export function getSocialFilter() {
    return _socialFilter;
}

export function setSocialFilter(val) {
    _socialFilter = val;
}

/* Если чатов нету */
function createEmptyStateNode() {
    const el = document.createElement('div');
    el.className = 'chat-empty';
    el.innerHTML = `
        <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 40px 20px; color: #9a9a9a;">
            <div style="font-size: 36px; margin-bottom: 12px;">
                <svg width="50" height="30" viewBox="0 0 21 19" fill="none" xmlns="http://www.w3.org/2000/svg"> 
                    <path 
                        d="M0.975586 3.34673C0.975586 1.65156 2.3498 0.277344 4.04497 0.277344H17.8572C19.5524 0.277344 20.9266 1.65156 20.9266 3.34673V11.7875C20.9266 13.4827 19.5507 14.8569 17.8556 14.8569C12.8822 14.8569 9.08809 14.8569 4.04671 14.8569C2.35153 14.8569 0.975586 13.4827 0.975586 11.7875V3.34673Z" 
                        fill="#4B4C4E"/> 
                    <path 
                        d="M14.0192 13.3183C14.4041 13.3221 20.5416 12.5548 20.4847 13.3183C20.4277 14.0817 14.4041 18.8804 14.0192 18.6897C13.6343 18.499 13.6343 13.3144 14.0192 13.3183Z" 
                        fill="#4B4C4E"/> 
                </svg>
            </div>
            <div style="font-size:16px;margin-bottom:10px;">У вас еще нет ни одного чата</div>
        </div>
    `;
    return el;
}

export function renderChats() {
    const mainChatList = document.getElementById('main-chat-list');
    if (!mainChatList) return; 
    mainChatList.innerHTML = "";

    // Отфильтруем chatsData по services
    const filtered = (Array.isArray(chatsData) ? chatsData : []).filter(chat => {
        const filter = getSocialFilter();
        switch (filter) {
            case "whatsapp": return chat.service === "whatsapp_business_account";
            case "instagram": return chat.service === "instagram";
            case "telegram": return chat.service === "telegram";
            default: return true;
        }
    });

    // Если после фильтра ничего нет - показываем пустое состояние
    if (!Array.isArray(filtered) || filtered.length === 0) {
        mainChatList.appendChild(createEmptyStateNode());
        return;
    }

    // Рендерим отфильтрованный массив
    filtered.forEach(chat => {
        const lastMsg = chat.last_message || "Нет сообщений";
        const lastTime = chat.last_time 
            ? new Date(chat.last_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : "";
        
        const el = document.createElement("div");
        el.className = `chat-item${chat.unread ? " unread" : ""}`;
        el.dataset.customerId = chat.customer_id;
        el.onclick = () => navigateToChat(chat.customer_id, chat.customer_name, chat.customer_avatar, chat.service);
        
        const unreadBadge = chat.unread_count && chat.unread_count > 0 
            ? `<div class="unread-badge">${chat.unread_count}</div>` 
            : "";

        
        // Создаём DOM элементы безопасно (не через innerHTML с вставкой внешних данных)
        const avatarWrap = document.createElement('div');
        avatarWrap.className = 'avatar-wrapper-chat';
        const avatarImg = document.createElement('img');
        avatarImg.className = 'chat-avatar';
        avatarImg.src = chat.customer_avatar || '/chat/images/defaultavatar.png';
        avatarImg.alt = 'Avatar';
        avatarWrap.appendChild(avatarImg);

        const socialIconSrc = iconMap[chat.service] || '';
        const socialIcon = document.createElement('img');
        socialIcon.className = 'social-icon';
        socialIcon.src = socialIconSrc;
        socialIcon.alt = 'Social Icon';
        socialIcon.style.display = socialIconSrc ? 'block' : 'none';
        avatarWrap.appendChild(socialIcon);

        const details = document.createElement('div');
        details.className = 'chat-details';
        const nameP = document.createElement('p');
        nameP.className = 'chat-name';
        nameP.textContent = chat.customer_name || 'Без имени';
        const msgP = document.createElement('p');
        msgP.className = 'chat-message';
        msgP.textContent = lastMsg;
        
        details.appendChild(nameP);
        details.appendChild(msgP);

        const right = document.createElement('div');
        right.className = 'chat-right';
        const timeDiv = document.createElement('div');
        timeDiv.className = 'chat-time';
        timeDiv.textContent = lastTime;
        right.appendChild(timeDiv);

        // Количество непрочитанных
        const unreadCount = (typeof chat.unread_count === 'number')
            ? chat.unread_count
            : (chat.unread ? 1 : 0);
        if (unreadCount && unreadCount > 0) {
            const badge = document.createElement('div');
            badge.className = 'unread-badge';
            badge.textContent = String(unreadCount);
            right.appendChild(badge);
            el.classList.add('unread');
        }

        el.appendChild(avatarWrap);
        el.appendChild(details);
        el.appendChild(right);

        mainChatList.appendChild(el);
    });
}

function getChatsEndpoint() {
    if (role === 'business') return '/business/api/chats';
    return '/api/chats';
}

// Функция для загрузки свежих данных
export async function fetchChats() {
    try {
        const endpoint = getChatsEndpoint();
        const resp = await fetch(endpoint);
        if (!resp.ok) throw new Error("Не удалось получить чаты: " + resp.status);

        const data = await resp.json();
        chatsData.length = 0;
        chatsData.push(...data);
        renderChats();
    } catch (err) {
        console.error(err)
        showNotification("Ошибка обновления списка чатов");
        renderChats();
    }
}

// Автозапуск при загрузке страницы
document.addEventListener('DOMContentLoaded', () => {
    renderChats();
});