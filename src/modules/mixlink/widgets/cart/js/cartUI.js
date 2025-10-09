// cartUI.js
(function(){
    const selectors = {
        cartIconContainerId: 'cart-icon-container',
        cartButtonId: 'cart-button',
        cartCountId: 'cart-count',
        cartModalId: 'cart-modal',
        cartItemsContainerId: 'cart-items-container',
        cartTotalPriceId: 'cart-total-price',
        proceedToCheckoutId: 'proceed-to-checkout',
        closeCartModalId: 'close-cart-modal'
    };

    function $(id){ return document.getElementById(id); }

    function formatPrice(n){ return Math.round(n).toLocaleString() + ' ₸'; }

    function renderCart(){
        const cart = window.CartStore.load();
        const container = $(selectors.cartItemsContainerId);
        const totalEl = $(selectors.cartTotalPriceId);
        const countEl = $(selectors.cartCountId);
        const cartButton = $(selectors.cartButtonId);
        const cartIconContainer = $(selectors.cartIconContainerId);
        if (!container || !totalEl || !countEl) return;

        container.innerHTML = '';
        let fragment = document.createDocumentFragment();

        // Создаем элемент товара
        cart.forEach((item, idx) => {
            const itemPrice = Number(item.price) || 0;
            const subtotal = itemPrice * (Number(item.quantity)||1);
            const el = document.createElement('div');
            el.className = 'cart-item';
            el.innerHTML = `
                <img src="${item.image || '/mixlink/widgets/images/defult_product.svg'}" alt="" class="cart-item-image">
                <div class="cart-item-info">
                    <button class="remove-from-cart" data-index="${idx}" aria-label="Удалить товар">×</button>
                    <div class="cart-item-title">${escapeHtml(item.name)}</div>
                    <div class="cart-item-price">${(item.quantity||1)} x ${itemPrice.toLocaleString()} ₸ = ${Math.round(subtotal).toLocaleString()} ₸</div>
                    <div class="cart-item-controls">
                        <button class="decrease-quantity" data-index="${idx}" aria-label="Уменьшить количество">-</button>
                        <span class="cart-quantity" data-index="${idx}">${item.quantity}</span>
                        <button class="increase-quantity" data-index="${idx}" aria-label="Увеличить количество">+</button>
                    </div>
                </div>
            `;
            fragment.appendChild(el);
        });

        // Если корзина пустая — показываем сообщение
        if (!cart || cart.length === 0) {
            const empty = document.createElement('div');
            empty.className = 'cart-empty-message';
            empty.textContent = 'Вы не добавили ни один товар';
            container.appendChild(empty);
            totalEl.textContent = formatPrice(0);
            countEl.textContent = '0';

            // Скрываем иконку корзины
            if (cartIconContainer) {
                cartIconContainer.classList.add('hidden');
                cartIconContainer.setAttribute('aria-hidden', 'true');
            }
            // Скрываем модалку если открыта
            const modal = $(selectors.cartModalId);
            if (modal) modal.classList.add('hidden');
            return;
        }

        container.appendChild(fragment);
        
        const total = window.CartStore.totalPrice();
        totalEl.textContent = formatPrice(total);
        countEl.textContent = String(window.CartStore.totalItems() || cart.length);

        // Показываем иконку корзины
        if (cartIconContainer) {
            cartIconContainer.classList.remove('hidden');
            cartIconContainer.setAttribute('aria-hidden', 'false');
        }
    }

    function escapeHtml(s){ 
        return String(s||'').replace(/[&<>"']/g, c=>({ '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;' })[c]); 
    }

    function openCart(){ 
        const modal = $(selectors.cartModalId); 
        if (!modal) return;
        renderCart(); 
        modal.classList.remove('hidden');
        modal.classList.add('visible'); 
    }

    function closeCart(){ 
        const modal = $(selectors.cartModalId); 
        if (!modal) return;
        modal.classList.remove('visible');
        modal.classList.add('hidden');
    }


    function init(){
        document.addEventListener('click', (e) => {
            const addBtn = e.target && e.target.closest ? e.target.closest('.add-to-cart') : null;
            if (addBtn) {
                const card = (addBtn.closest && (addBtn.closest('.product-modal-content') || addBtn.closest('.product-card'))) || addBtn;
                const name = (card && card.querySelector && card.querySelector('#modal-product-title')?.textContent) || (card && card.dataset && card.dataset.name) 
                    || (card && card.querySelector && card.querySelector('.product-name')?.textContent) || 'Товар';
                const priceAttr = (card && card.querySelector && card.querySelector('#modal-product-price')?.getAttribute('data-price')) 
                    || (card && card.dataset && card.dataset.price) || '';
                const image = (card && card.querySelector && (card.querySelector('#image-gallery img')?.src || card.querySelector('.product-image img')?.src)) 
                    || (card && card.dataset && card.dataset.image) || '/mixlink/widgets/images/defult_product.svg';
                const quantity = (card && card.querySelector && parseInt(card.querySelector('#quantity')?.textContent, 10)) || 1;

                const price = Number(priceAttr || 0) || 0;

                window.CartStore.add({ 
                    name: name.trim(), 
                    price, 
                    image, 
                    quantity 
                });
                renderCart();
                showNotification(`Добавлено: ${name}`);
                return;
            }

            // Открыть / закрыть корзину
            if (e.target.closest(`#${selectors.cartButtonId}`)) { openCart(); return; }
            if (e.target.closest(`#${selectors.closeCartModalId}`)) { closeCart(); return; }

            // Удалить товар из корзиты
            const remove = e.target.closest('.remove-from-cart');
            if (remove){
                const idx = parseInt(remove.dataset.index,10);
                window.CartStore.remove(idx);
                renderCart();
                return;
            }

            // increase / decrease
            const inc = e.target.closest('.increase-quantity');
            if (inc) { 
                const idx = parseInt(inc.dataset.index,10); 
                window.CartStore.updateQuantity(idx, (window.CartStore.load()[idx].quantity||1) + 1); 
                renderCart(); 
                return; 
            }
            const dec = e.target.closest('.decrease-quantity');
            if (dec) { 
                const idx = parseInt(dec.dataset.index,10); 
                const q = Math.max(1, (window.CartStore.load()[idx].quantity||1) - 1);
                window.CartStore.updateQuantity(idx, q); 
                renderCart(); 
                return; 
            }
        });

        const proceedBtn = document.getElementById(selectors.proceedToCheckoutId);
        if (proceedBtn) proceedBtn.addEventListener('click', () => {
            closeCart();
            if (window.openCheckoutWidget) window.openCheckoutWidget();
        });

        renderCart();
    }

    // expose public
    window.CartUI = { openCart, closeCart, renderCart, init };

    // auto-init
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
