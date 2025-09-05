// notificationsFull.js
const LIST_URL = '/business/notifications/list';
const MARK_URL = '/business/notifications/mark_read';

function el(tag, attrs={}, children=[]){
    const e = document.createElement(tag);
    Object.entries(attrs).forEach(([k,v]) => { if (k === 'class') e.className = v; else if (k === 'html') e.innerHTML = v; else e.setAttribute(k, v); });
    (Array.isArray(children)?children:[children]).forEach(c => { if (!c) return; if (typeof c === 'string') e.appendChild(document.createTextNode(c)); else e.appendChild(c); });
    return e;
}

function formatDate(dt){
    try { return new Date(dt).toLocaleString(); } catch(e) { return dt; }
}

async function fetchList(){
    try {
        const r = await fetch(LIST_URL, { credentials: 'same-origin' });
        if (!r.ok) throw new Error('fetch failed ' + r.status);
        return await r.json();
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

// вычислить сумму заказа: суммируем price*qty, безопасно
function calcOrderTotal(payload){
    if (!payload) return 0;
    const cart = payload.cart || [];
    let total = 0;
    cart.forEach(item => {
        const price = Number(item.price || item.unit_price || 0) || 0;
        const qty = Number(item.qty || item.quantity || item.count || 1) || 1;
        total += price * qty;
    });
    return total;
}
function renderOrderNotification(n){
    const wrapper = el('div', {class: 'notification-full-item', 'data-id': n.id});

    // шапка: дата + меню
    const header = el('div', {class: 'notification-full-header'});
    header.appendChild(el('div', {class: 'notification-full-date'}, formatDate(n.created_at)));
    header.appendChild(
      el('button', {class: 'menu-btn', 'data-id': n.id, title: 'Меню'},
        el('img', {src: '/common/images/dots.svg', alt: 'menu'})
      )
    );
    wrapper.appendChild(header);

    // текст уведомления
    const payload = (typeof n.payload === 'string') ? JSON.parse(n.payload) : (n.payload || {});
    const cart = payload.cart || [];
    const first = cart[0] || {};
    const title = first.name || payload.title || `Заказ #${payload.order_id || n.id}`;
    const total = calcOrderTotal(payload);
    const totalText = new Intl.NumberFormat('ru-RU').format(total) + ' ₸';
    const text = `Поступил новый заказ на товар "${title}" на сумму "${totalText}"`;
    wrapper.appendChild(el('div', {class: 'notification-full-text'}, text));

    // картинка (если есть)
    const imgSrc = first.image || payload.image || null;
    if (imgSrc) {
        const imgWrap = el('div', {class: 'notification-full-image'});
        imgWrap.appendChild(el('img', {src: imgSrc, alt: title, class: 'notification-full-thumb'}));
        wrapper.appendChild(imgWrap);
    }

    // кнопки действия
    const actions = el('div', {class: 'notification-full-actions'});
    const openBtn = el('button', {class: 'checkout-submit-btn'}, 'Открыть заказ');
    openBtn.addEventListener('click', () => {
        const oid = payload.order_id || n.id;
        if (oid) window.location.href = '/business/orders?order_id=' + encodeURIComponent(oid);
        else window.location.href = '/business/orders';
    });
    const markBtn = el('button', {class: 'checkout-submit-btn'}, 'Отметить прочитанным');
    markBtn.addEventListener('click', async () => {
        const ok = await markRead([n.id]);
        if (ok) {
            wrapper.classList.remove('unread');
            wrapper.classList.add('read');
        }
    });

    actions.appendChild(openBtn);
    actions.appendChild(markBtn);
    wrapper.appendChild(actions);

    // статус прочитанности
    if (!n.is_read) wrapper.classList.add('unread'); else wrapper.classList.add('read');

    return wrapper;
}


async function renderAll(){
    const container = document.getElementById('notifications-all-list');
    const empty = document.getElementById('notifications-all-empty');
    container.innerHTML = '';

    const list = await fetchList();
    if (list === null) {
        if (empty) empty.textContent = 'Ошибка загрузки. Проверьте консоль.';
        return;
    }
    if (!list || list.length === 0) {
        if (empty) empty.textContent = 'У вас нет уведомлений.';
        return;
    } else {
        if (empty) empty.style.display = 'none';
    }

    // сортировать по дате (новые сверху) — сервер уже должен отдавать в таком виде, но перестрахуемся
    list.sort((a,b) => new Date(b.created_at) - new Date(a.created_at));
    list.forEach(n => {
        if (n.type === 'order') {
            container.appendChild(renderOrderNotification(n));
        } else {
            // если другой тип — простая карточка
            const w = el('div', {class: 'notification-full-item other', 'data-id': n.id});
            w.appendChild(el('div', {class: 'notification-full-date'}, formatDate(n.created_at)));
            const payload = (typeof n.payload === 'string') ? JSON.parse(n.payload) : (n.payload || {});
            w.appendChild(el('div', {class: 'notification-full-text'}, (payload && (payload.text || payload.message)) || 'Новое уведомление'));
            container.appendChild(w);
        }
    });
}

// init
renderAll();


// --- Глобальное меню для уведомлений ---
const menu = document.createElement('div');
menu.className = 'notification-menu';
menu.innerHTML = `
  <button type="button" class="mark-read-btn">Отметить как прочитанное</button>
  <button type="button" class="delete-btn danger">Удалить</button>
`;
document.body.appendChild(menu);

let currentNotificationId = null;

// обработка клика на "..."
document.addEventListener('click', (e) => {
  const btn = e.target.closest('.menu-btn');
  if (btn) {
    const id = btn.dataset.id;
    currentNotificationId = id;
    const rect = btn.getBoundingClientRect();
    menu.style.top = `${rect.bottom + window.scrollY + 4}px`;
    menu.style.left = `${rect.left + window.scrollX - menu.offsetWidth + btn.offsetWidth}px`;
    menu.style.display = 'flex';
    return;
  }

  // клик вне меню — закрываем
  if (!e.target.closest('.notification-menu')) {
    menu.style.display = 'none';
  }
});
menu.querySelector('.mark-read-btn').addEventListener('click', async () => {
  if (!currentNotificationId) return;
  await fetch('/business/notifications/mark_read', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ids: [Number(currentNotificationId)] }) // фикс
  });
  menu.style.display = 'none';
  document.querySelector(`.notification-full-item[data-id="${currentNotificationId}"]`)
    ?.classList.add('read'); // фикс по классу
});

menu.querySelector('.delete-btn').addEventListener('click', async () => {
  if (!currentNotificationId) return;
  await fetch('/business/notifications/delete', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id: Number(currentNotificationId) })
  });
  menu.style.display = 'none';
  document.querySelector(`.notification-full-item[data-id="${currentNotificationId}"]`)
    ?.remove(); // фикс по классу
});
