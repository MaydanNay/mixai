// notificationsMain.js
const LIST_URL = '/business/notifications/list';
const MARK_URL = '/business/notifications/mark_read';
const POLL_MS = 10000;

function el(tag, attrs={}, children=[]){
    const e = document.createElement(tag);
    Object.entries(attrs).forEach(([k,v]) => {
        if (k === 'class') e.className = v;
        else if (k === 'html') e.innerHTML = v;
        else e.setAttribute(k, v);
    });
    (Array.isArray(children)?children:[children]).forEach(c => {
        if (!c) return;
        if (typeof c === 'string') e.appendChild(document.createTextNode(c));
        else e.appendChild(c);
    });
    return e;
}
function formatDate(dt){
    try { const d = new Date(dt); return d.toLocaleString(); } catch(e){ return dt; }
}

async function fetchList(){
    try {
        const r = await fetch(LIST_URL, { credentials: 'same-origin' });
        if (!r.ok) throw new Error('fetch failed ' + r.status);
        const data = await r.json();
        return data;
    } catch(e){
        console.error('fetch notifications error', e);
        return null;
    }
}

async function markRead(ids){
    try {
        const r = await fetch(MARK_URL, {
            method: 'POST',
            headers: {'Content-Type':'application/json'},
            credentials: 'same-origin',
            body: JSON.stringify({ ids })
        });
        if (!r.ok) throw new Error('mark failed');
        return true;
    } catch(e){
        console.error('mark read error', e);
        return false;
    }
}

// Рисует единственный свёрнутый блок "Заказы". При клике — редирект на /business/notifications/all
function renderOrdersBlock(orderNotifications){
    const wrapper = el('div', {class: 'notification-item orders-summary', role: 'button', tabindex: 0});
    const latest = orderNotifications[0] || {};
    const payload = (typeof latest.payload === 'string') ? JSON.parse(latest.payload) : (latest.payload || {});
    const first = (payload && payload.cart && payload.cart[0]) || {};

    const header = el('div', {class: 'notification-item-header'});
    const meta = el('div', {class: 'notification-item-meta'}, [
        el('div', {class: 'notification-item-type'}, 'orders'),
        el('div', {class: 'notification-item-date'}, formatDate(latest.created_at))
    ]);
    header.appendChild(meta);
    header.appendChild(el('div', {class: 'notification-item-title'}, `Заказы (${orderNotifications.length})`));

    const body = el('div', {class: 'notification-item-body orders-collapsed'}, [
        el('div', {class: 'order-latest'}, [
            first.image ? el('img', {src: first.image, class: 'notification-thumb', alt: first.name || 'Товар'}) : el('div', {class: 'notification-thumb-placeholder'}),
            el('div', {class: 'order-latest-info'}, [
                el('div', {class: 'order-latest-title'}, first.name || `Заказ #${(payload && payload.order_id) || latest.id}`),
                el('div', {class: 'order-latest-meta'}, `${formatDate(latest.created_at)} · ${(payload && payload.cart && payload.cart.length) || 0} шт.`)
            ])
        ]),
        el('div', {class: 'order-latest-short'}, (payload && payload.text) || `Новый заказ — ${first.name || ''}`)
    ]);

    wrapper.appendChild(header);
    wrapper.appendChild(body);

    // кликаем — открываем отдельную страницу со всем списком
    wrapper.addEventListener('click', () => {
        window.location.href = '/business/notifications/all';
    });

    wrapper.addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter' || ev.key === ' ') {
            ev.preventDefault();
            window.location.href = '/business/notifications/all';
        }
    });

    return wrapper;
}

async function refresh(){
    const list = await fetchList();
    const container = document.getElementById('notifications-list');
    const empty = document.getElementById('notifications-empty');
    const root = document.getElementById('notification-root');
    if (!container) return;
    container.innerHTML = '';

    if (list === null) {
        if (empty) empty.textContent = 'Ошибка загрузки уведомлений — см. консоль.';
        return;
    }
    if (!list || list.length === 0){
        if (root) root.style.display = 'none';
        const badge = document.getElementById('unread-count');
        if (badge) { badge.style.display = 'none'; badge.textContent = ''; }
        return;
    } else {
        if (root) root.style.display = '';
        if (empty) empty.style.display = 'none';
    }

    const unreadCount = list.filter(x => !x.is_read).length;
    const badge = document.getElementById('unread-count');
    if (badge) {
        if (unreadCount > 0) {
            badge.textContent = unreadCount;
            badge.style.display = 'inline-block';
            badge.setAttribute('aria-label', `${unreadCount} непрочитанных уведомлений`);
        } else {
            badge.style.display = 'none';
            badge.textContent = '';
        }
    }

    const orders = [], others = [];
    list.forEach(n => {
        try { if (typeof n.payload === 'string') n.payload = JSON.parse(n.payload); } catch(e) {}
        if (n.type === 'order') orders.push(n); else others.push(n);
    });

    if (orders.length) {
        container.appendChild(renderOrdersBlock(orders));
    }

    // покажем несколько общих уведомлений (если нужны)
    others.slice(0,10).forEach(n => {
        const item = el('div', {class: 'notification-item', 'data-id': n.id});
        const header = el('div', {class: 'notification-item-header'});
        const meta = el('div', {class: 'notification-item-meta'}, [
            el('div', {class: 'notification-item-type'}, n.type || 'notice'),
            el('div', {class: 'notification-item-date'}, formatDate(n.created_at))
        ]);
        header.appendChild(meta);
        header.appendChild(el('div', {class: 'notification-item-title'}, n.type || 'Уведомление'));
        const body = el('div', {class: 'notification-item-body'}, [
            el('div', {class: 'notification-text'}, (n.payload && n.payload.text) || 'Новое уведомление')
        ]);
        item.appendChild(header); item.appendChild(body);
        if (!n.is_read) item.classList.add('unread'); else item.classList.add('read');
        container.appendChild(item);
    });
}

document.getElementById('mark-all-read')?.addEventListener('click', async () => {
    const rows = Array.from(document.querySelectorAll('#notifications-list .notification-item'));
    const ids = rows.map(r => Number(r.dataset.id)).filter(Boolean);
    // orders block redirect — no ids on main block; better to fetch full list on server side, but we will attempt to mark all using a fetch to list then mark ids
    try {
        const r = await fetch(LIST_URL, { credentials: 'same-origin' });
        if (r.ok) {
            const data = await r.json();
            const allIds = data.map(x => x.id).filter(Boolean);
            if (!allIds.length) return;
            const ok = await markRead(allIds);
            if (ok) await refresh();
        } else {
            console.warn('mark all read: cannot fetch list to collect ids', r.status);
        }
    } catch(e){ console.error(e); }
});

(async function init(){
    await refresh();
    setInterval(refresh, POLL_MS);
})();
