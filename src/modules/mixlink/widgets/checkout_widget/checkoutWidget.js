document.addEventListener("DOMContentLoaded", () => {
  const proceedToCheckoutBtn = document.getElementById("proceed-to-checkout");
  const checkoutWidget = document.getElementById("checkout-widget");
  const cartModal = document.getElementById("cart-modal");

  if (proceedToCheckoutBtn) {
    proceedToCheckoutBtn.addEventListener("click", () => {
      cartModal.style.display = "none";
      checkoutWidget.classList.remove("hidden");

      // Дополнительно можно вызвать функцию, которая заполнит чек данными из корзины
      renderReceiptItems(); 
    });
  }
});

// Пример заполнения "чека" (receipt) из массива
function renderReceiptItems(cart) {
  const receiptItemsContainer = document.getElementById("receipt-items");
  const receiptTotal = document.getElementById("receipt-total");

  receiptItemsContainer.innerHTML = "";
  let total = 0;

  cart.forEach(item => {
      const li = document.createElement("li");
      li.className = "receipt-item";
      
      const subtotal = item.price * item.quantity;
      total += subtotal;
      
      li.innerHTML = `
          <div class="receipt-item-name">${item.name}</div>
          <div>
              <span class="receipt-item-quantity">${item.quantity} x ${item.price.toLocaleString()} ₸</span>
              <span class="receipt-item-subtotal">= ${subtotal.toLocaleString()} ₸</span>
          </div>
      `;
      receiptItemsContainer.appendChild(li);
  });

  receiptTotal.textContent = total.toLocaleString() + " ₸";
}


document.addEventListener("DOMContentLoaded", () => {
  const cart = JSON.parse(localStorage.getItem("cart")) || [];
  const checkoutWidget = document.getElementById("checkout-widget");
  const checkoutBackBtn = document.getElementById("checkout-back-btn");
  const receiptItems = document.getElementById("receipt-items");
  const receiptTotal = document.getElementById("receipt-total");
  const checkoutForm = document.getElementById("checkout-form");

    // Функция, которая рендерит список товаров (чек) из корзины
    function renderReceiptItems(cart) {
        receiptItems.innerHTML = "";
        let total = 0;

        if (cart.length === 0) {
            receiptItems.innerHTML = `<li class="receipt-item">Корзина пуста</li>`;
            receiptTotal.textContent = "0 ₸";
            return;
        }

        cart.forEach(item => {
            const unitPrice = Number(item.unitPrice) || Number(item.price) || 0;
            const itemSubtotal = unitPrice * item.quantity;
            total += itemSubtotal;

            const li = document.createElement("li");
            li.classList.add("receipt-item");
            li.innerHTML = `
                <div class="receipt-item-name">${item.name}</div>
                <div class="receipt-item-quantity">${item.quantity} x ${unitPrice.toLocaleString()} ₸</div>
                <div class="receipt-item-subtotal">= ${itemSubtotal.toLocaleString()} ₸</div>
            `;
            receiptItems.appendChild(li);
        });

        receiptTotal.textContent = total.toLocaleString() + " ₸";
    }

    // Функция для открытия виджета оформления заказа
    function openCheckoutWidget() {
        const cartModal = document.getElementById("cart-modal");
        if (cartModal) {
            cartModal.style.display = "none";
        }
        const cart = JSON.parse(localStorage.getItem("cart")) || [];
        renderReceiptItems(cart);
        checkoutWidget.classList.remove("hidden");
    }

    // Функция для закрытия виджета оформления заказа
    function closeCheckoutWidget() {
        checkoutWidget.classList.add("hidden");
    }

    // Обработчик на кнопку "Оформить заказ" (в корзине)
    const proceedToCheckoutBtn = document.getElementById("proceed-to-checkout");
    if (proceedToCheckoutBtn) {
        proceedToCheckoutBtn.addEventListener("click", () => {
            openCheckoutWidget();
        });
    }

    // Обработчик на кнопку "Назад" в виджете оформления заказа
    if (checkoutBackBtn) {
        checkoutBackBtn.addEventListener("click", () => {
            closeCheckoutWidget();
            // При желании можно вернуть отображение корзины
            document.getElementById("cart-modal").style.display = "block";
        });
    }

    // Обработчик отправки формы заказа
    if (checkoutForm) {
        checkoutForm.addEventListener("submit", function (e) {
            e.preventDefault();
            
            const customerName = document.getElementById("customer-name").value.trim();
            const customerPhone = document.getElementById("customer-phone").value.trim();
            const customerAddress = document.getElementById("customer-address").value.trim();
            const customerComment = document.getElementById("customer-comment").value.trim();
            showNotification(`Ваш заказ отправлен! С вами свяжется менеджер для подтверждения.\n\nДанные заказа:\n${receiptItems.innerText}\nОбщая сумма: ${receiptTotal.textContent}\n\nВаши данные:\nИмя: ${customerName}\nТелефон: ${customerPhone}\nАдрес: ${customerAddress}\nКомментарий: ${customerComment}`);

            // Очистить корзину
            localStorage.removeItem("cart");

            // Скрываем виджет оформления заказа
            closeCheckoutWidget();

            // Сбрасываем форму
            checkoutForm.reset();
        });
    }
});


document.addEventListener("DOMContentLoaded", function () {
    const commentBox = document.getElementById("customer-comment");

    commentBox.addEventListener("input", function () {
        this.style.height = "auto"; // Сбрасываем высоту перед измерением
        this.style.height = Math.min(this.scrollHeight, 300) + "px"; // Увеличиваем, но не выше 300px
    });
});


document.addEventListener('DOMContentLoaded', () => {
    const checkoutForm = document.getElementById('checkout-form');
    if (!checkoutForm) return;

    checkoutForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const nameEl = document.getElementById('customer-name');
        const phoneEl = document.getElementById('customer-phone');
        const commentEl = document.getElementById('customer-comment');

        const cart = JSON.parse(localStorage.getItem('cart') || '[]');
        if (!cart.length) {
            alert('Корзина пуста');
            return;
        }

        const payload = {
            cart,
            customer_name: nameEl.value.trim(),
            customer_phone: phoneEl.value.trim(),
            customer_comment: commentEl.value.trim()
        };

        const mxrEl = document.getElementById('page-mxr');
        const pageMxr = mxrEl ? mxrEl.dataset.mxr : null;
        if (!pageMxr) {
            console.error('mxr not found in DOM');
            alert('Не удалось определить владельца страницы');
            return;
        }

        try {
            const resp = await fetch(`/${encodeURIComponent(pageMxr)}/order`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
            });

            if (!resp.ok) {
                const data = await resp.json().catch(()=>({}));
                const msg = data.detail || 'Ошибка сервера';
                alert('Ошибка при оформлении заказа: ' + msg);
                return;
            }

            // Успех
            localStorage.removeItem('cart');
            // обновим UI: скрываем виджет или перезагружаем страницу
            alert('Заказ отправлен. Бизнес получил уведомление.');
            window.location.reload();
        } catch (err) {
            console.error('network error', err);
            alert('Ошибка сети при отправке заказа');
        }
    });
});
