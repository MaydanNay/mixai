// cartUI.js
(function(){
    const selectors = {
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
        if (!container || !totalEl || !countEl || !cartButton) return;

        container.innerHTML = '';
        let fragment = document.createDocumentFragment();

        // Создаем элемент товара
        cart.forEach((item, idx) => {
            const itemPrice = Number(item.price) || 0;
            const subtotal = itemPrice * (Number(item.quantity)||1);
            const el = document.createElement('div');
            el.className = 'cart-item';
            // el.innerHTML = `
            //     <img src="${item.image || '/mixlink/widgets/images/defult_product.svg'}" alt="" class="cart-item-image">
            //     <div class="cart-item-info">
            //         <button class="remove-from-cart" data-index="${idx}">×</button>
            //         <div class="cart-item-title">${escapeHtml(item.name)}</div>
            //         <div class="cart-item-price">${(item.quantity||1)} x ${itemPrice.toLocaleString()} ₸ = ${Math.round(subtotal).toLocaleString()} ₸</div>
            //         <div class="cart-item-controls">
            //             <button class="decrease-quantity" data-index="${idx}">-</button>
            //             <span class="cart-quantity" data-index="${idx}">${item.quantity}</span>
            //             <button class="increase-quantity" data-index="${idx}">+</button>
            //         </div>
            //     </div>
            // `;
            el.innerHTML = `
                <img src="${item.image || '/mixlink/widgets/images/defult_product.svg'}" alt="" class="cart-item-image">
                <div class="cart-item-info">
                    <button class="remove-from-cart" data-index="${idx}">×</button>
                    <div class="cart-item-title">${escapeHtml(item.name)}</div>
                    <div class="cart-item-price">${(item.quantity||1)} x ${itemPrice.toLocaleString()} ₸ = ${Math.round(subtotal).toLocaleString()} ₸</div>
                    <div class="cart-item-controls">
                    <button class="decrease-quantity" data-index="${idx}">-</button>
                    <span class="cart-quantity" data-index="${idx}">${item.quantity}</span>
                    <button class="increase-quantity" data-index="${idx}">+</button>
                    </div>
                </div>
            `;
            fragment.appendChild(el);
        });
        container.appendChild(fragment);
        totalEl.textContent = formatPrice(window.CartStore.totalPrice());
        countEl.textContent = window.CartStore.totalItems();
        if (cartButton && cartButton.parentElement) {
            cartButton.parentElement.style.display = (window.CartStore.totalItems() > 0) ? 'flex' : 'none';
        }
    }

    function escapeHtml(s){ 
        return String(s||'').replace(/[&<>"']/g, c=>({ '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;' })[c]); 
    }

    function openCart(){ 
        const modal = $(selectors.cartModalId); 
        if (modal) modal.classList.add('visible'); renderCart(); 
    }

    function closeCart(){ 
        const modal = $(selectors.cartModalId); 
        if (modal) modal.classList.remove('visible'); 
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
