// checkoutWidget.js
(function(){
    const WIDGET_ID = 'checkout-widget';
    const RECEIPT_ITEMS_ID = 'receipt-items';
    const RECEIPT_TOTAL_ID = 'receipt-total';
    const FORM_ID = 'checkout-form';
    const BACK_BTN_ID = 'checkout-back-btn';

    function $(id){ return document.getElementById(id); }
    function formatPrice(n){ return Math.round(n).toLocaleString() + ' ₸'; }

    function renderReceipt(){
        const widget = $(WIDGET_ID); 
        if (!widget) return;

        const itemsEl = $(RECEIPT_ITEMS_ID); 
        const totalEl = $(RECEIPT_TOTAL_ID);
        if (!itemsEl || !totalEl) return;

        const cart = window.CartStore.load();
        itemsEl.innerHTML = '';
        if (!cart.length) {
            itemsEl.innerHTML = '<li class="receipt-item">Корзина пуста</li>';
            totalEl.textContent = '0 ₸';
            return;
        }
        let total = 0;
        const frag = document.createDocumentFragment();
        cart.forEach(i => {
            const price = Number(i.price)||0; const qty = Number(i.quantity)||1;
            const subtotal = price * qty; total += subtotal;
            const li = document.createElement('li'); li.className = 'receipt-item';
            li.innerHTML = `<div class="receipt-item-name">${escapeHtml(i.name)}</div>
                <div class="receipt-item-quantity">${qty} x ${price.toLocaleString()} ₸</div>
                <div class="receipt-item-subtotal">= ${Math.round(subtotal).toLocaleString()} ₸</div>
            `;
            frag.appendChild(li);
        });
        itemsEl.appendChild(frag);
        totalEl.textContent = formatPrice(total);
    }

    function escapeHtml(s){ return String(s||'').replace(/[&<>"']/g, c=>({ '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;' })[c]); }

    function openWidget(){
        const widget = $(WIDGET_ID); 
        if (!widget) return;

        renderReceipt();
        widget.classList.remove('hidden');
        const nameInput = document.getElementById('customer-name');
        if (nameInput) nameInput.focus();
    }

    function closeWidget(){
        const widget = $(WIDGET_ID); 
        if (!widget) return;
        widget.classList.add('hidden');
    }

    async function submitOrder(e){
        e.preventDefault();
        const form = $(FORM_ID); if (!form) return;
        const name = (document.getElementById('customer-name')?.value || '').trim();
        const phone = (document.getElementById('customer-phone')?.value || '').trim();
        const comment = (document.getElementById('customer-comment')?.value || '').trim();
        if (!phone) { showNotification('Укажите номер телефона'); return; }

        const rawCart = window.CartStore.getSanitizedForBackend();
        if (!rawCart.length) { showNotification('Корзина пуста'); return; }

        const sanitizedCart = rawCart.map(i => ({ name: i.name, price: Number(i.price)||0, image: i.image, quantity: Number(i.quantity)||1 }));

        const mxrEl = document.getElementById('page-mxr');
        const pageMxr = mxrEl ? mxrEl.dataset.mxr : null;
        if (!pageMxr) { showNotification('Не удалось определить владельца страницы'); return; }

        const payload = { cart: sanitizedCart, customer_name: name, customer_phone: phone, customer_comment: comment };

        const submitBtn = form.querySelector('button[type="submit"]');
        if (submitBtn) { submitBtn.disabled = true; submitBtn.textContent = 'Отправка...'; }

        try {
            const res = await fetch(`/${encodeURIComponent(pageMxr)}/order`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            if (!res.ok){
                const data = await res.json().catch(()=>({}));
                const detail = data.detail || data.error || 'Ошибка сервера';
                showNotification('Ошибка при отправке: ' + detail);
                if (submitBtn) { submitBtn.disabled = false; submitBtn.textContent = 'Заказать'; }
                return;
            }

            // success
            window.CartStore.clear();
            renderReceipt();
            closeWidget();
            showNotification('Заказ отправлен. Бизнес получил уведомление.');
        } catch(err){
            console.error(err);
            showNotification('Ошибка сети при отправке заказа');
            if (submitBtn) { submitBtn.disabled = false; submitBtn.textContent = 'Заказать'; }
        }
    }

    function init(){
        window.openCheckoutWidget = openWidget;

        const form = $(FORM_ID);
        if (form) form.addEventListener('submit', submitOrder);

        const back = $(BACK_BTN_ID);
        if (back) back.addEventListener('click', () => {
            closeWidget();
            const cartModal = document.getElementById('cart-modal'); if (cartModal) cartModal.style.display = 'block';
        });

        // auto-resize comment textarea
        const commentBox = document.getElementById('customer-comment');
        if (commentBox){
            commentBox.addEventListener('input', function(){ this.style.height='auto'; this.style.height = Math.min(this.scrollHeight,300) + 'px'; });
        }
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
