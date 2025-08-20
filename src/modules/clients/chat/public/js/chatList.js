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
        <div style="display:flex;flex-direction:column;align-items:center;justify-content:center;padding:40px 20px;color:#9a9a9a;">
            <div style="font-size:36px;margin-bottom:12px;">💬</div>
            <div style="font-size:16px;margin-bottom:10px;">У вас нет ни одного чата</div>
            <button class="chat-refresh-btn" style="padding:8px 12px;border-radius:6px;border:1px solid #333;background:#222;color:#fff;cursor:pointer;">
                Обновить
            </button>
        </div>
    `;

    // Делегируем кнопку
    const btn = el.querySelector('.chat-refresh-btn');
    if (btn) btn.addEventListener('click', () => {
        if (typeof window.fetchChats === 'function') {
            window.fetchChats();
        } else {
            try { 
                fetchChats();
            } catch (e) {
                console.warn('fetchChats not available', e); 
            }
        }
    });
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
        const lastTime = chat.last_time ? new Date(chat.last_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : "";
        
        const el = document.createElement("div");
        el.className = `chat-item${chat.unread ? " unread" : ""}`;
        el.dataset.customerId = chat.customer_id;
        el.onclick = () => navigateToChat(chat.customer_id, chat.customer_name, chat.customer_avatar, chat.service);
        
        // const socialIconSrc = iconMap[chat.service] || '';
        // el.innerHTML = `
        //     <div class="avatar-wrapper-chat">
        //         <img src="${chat.customer_avatar}" alt="Avatar" class="chat-avatar">
        //         <img class="social-icon" src="${socialIconSrc}" alt="Social Icon" style="display: ${socialIconSrc ? 'block' : 'none'}">
        //     </div>
        //     <div class="chat-details">
        //         <p class="chat-name">${chat.customer_name}</p>
        //         <p class="chat-message">${lastMsg}</p>
        //     </div>
        //     <div class="chat-time">${lastTime}</div>
        // `;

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
        right.className = 'chat-time';
        right.textContent = lastTime;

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