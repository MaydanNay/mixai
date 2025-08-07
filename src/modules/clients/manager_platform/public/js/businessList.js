import { iconMap } from '/chat/js/iconMap.js';

const mainChatList = document.getElementById('main-chat-list');
const businessesData = window.initialBusinesses || [];

export function renderBusinesses() {
    mainChatList.innerHTML = "";

    businessesData.forEach(biz => {
        const el = document.createElement("div");
        el.className = `chat-item`;
        // сюда можно прокинуть data-business-id, если понадобится
        el.dataset.businessId = biz.business_id;

        const avatarSrc = biz.business_avatar || '/chat/images/defaultavatar.png';
        const socialIconSrc = iconMap[biz.service] || ''; // или другой иконки

        el.innerHTML = `
            <div class="avatar-wrapper-chat">
                <img src="${avatarSrc}" alt="Avatar" class="chat-avatar">
                <img class="social-icon" src="${socialIconSrc}"
                     alt="Icon" style="display: ${socialIconSrc ? 'block' : 'none'}">
            </div>
            <div class="chat-details">
                <p class="chat-name">${biz.business_name}</p>
                <p class="chat-message">${biz.business_phone || ''}</p>
            </div>
            <!-- время убрал, но можно добавить -->
        `;
        // НЕ назначаем el.onclick — чтобы не открывалось окно чата
        mainChatList.appendChild(el);
    });
}

// рендерим сразу после загрузки
renderBusinesses();
