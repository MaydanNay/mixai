document.addEventListener("DOMContentLoaded", () => {
  // Элемент кнопки "Оформить заказ" в корзине
  const proceedToCheckoutBtn = document.getElementById("proceed-to-checkout");
  // Элемент виджета оформления заказа
  const checkoutWidget = document.getElementById("checkout-widget");
  // Элемент модального окна корзины
  const cartModal = document.getElementById("cart-modal");

  if (proceedToCheckoutBtn) {
    proceedToCheckoutBtn.addEventListener("click", () => {
      // Скрываем корзину
      cartModal.style.display = "none";
      // Показываем виджет оформления заказа (убираем класс hidden)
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
              <span class="receipt-item-quantity">${item.quantity} x ${item.price.toLocaleString()} тг.</span>
              <span class="receipt-item-subtotal">= ${subtotal.toLocaleString()} тг.</span>
          </div>
      `;
      receiptItemsContainer.appendChild(li);
  });

  receiptTotal.textContent = total.toLocaleString() + " тг.";
}


// function renderReceiptItems(cart) {
//   const receiptItemsContainer = document.getElementById("receipt-items");
//   const receiptTotal = document.getElementById("receipt-total");

//   receiptItemsContainer.innerHTML = "";
//   let total = 0;

//   cart.forEach(item => {
//     const li = document.createElement("li");
//     li.className = "receipt-item";
    
//     const subtotal = item.price * item.quantity;
//     total += subtotal;
    
//     li.innerHTML = `
//       <div class="receipt-item-name">${item.name}</div>
//       <div>
//         <span class="receipt-item-quantity">${item.quantity} x ${item.price.toLocaleString()} тг.</span>
//         <span class="receipt-item-subtotal">= ${subtotal.toLocaleString()} тг.</span>
//       </div>
//     `;
//     receiptItemsContainer.appendChild(li);
//   });

//   receiptTotal.textContent = total.toLocaleString() + " тг.";
// }



document.addEventListener("DOMContentLoaded", () => {
  // Элементы для корзины (они уже есть)
  const cart = JSON.parse(localStorage.getItem("cart")) || [];

  // Элементы для checkout-widget
  const checkoutWidget = document.getElementById("checkout-widget");
  const checkoutBackBtn = document.getElementById("checkout-back-btn");
  const receiptItems = document.getElementById("receipt-items");
  const receiptTotal = document.getElementById("receipt-total");
  const checkoutForm = document.getElementById("checkout-form");

  // Функция, которая рендерит список товаров (чек) из корзины
  function renderReceiptItems(cart) {
      receiptItems.innerHTML = ""; // Очищаем список
      let total = 0;

      if (cart.length === 0) {
          receiptItems.innerHTML = `<li class="receipt-item">Корзина пуста</li>`;
          receiptTotal.textContent = "0 тг.";
          return;
      }

      cart.forEach(item => {
          // Цена за 1 шт. фиксирована — берем ее из item.unitPrice (если таковой хранится) или item.price, если вы сохраняете цену товара как цену за 1 шт.
          const unitPrice = Number(item.unitPrice) || Number(item.price) || 0;
          const itemSubtotal = unitPrice * item.quantity;
          total += itemSubtotal;

          const li = document.createElement("li");
          li.classList.add("receipt-item");
          li.innerHTML = `
              <div class="receipt-item-name">${item.name}</div>
              <div class="receipt-item-quantity">${item.quantity} x ${unitPrice.toLocaleString()} тг.</div>
              <div class="receipt-item-subtotal">= ${itemSubtotal.toLocaleString()} тг.</div>
          `;
          receiptItems.appendChild(li);
      });

      receiptTotal.textContent = total.toLocaleString() + " тг.";
  }

  // Функция для открытия виджета оформления заказа


  function openCheckoutWidget() {
    // Скрываем корзину, если она открыта (предположим, что cart-modal имеет id "cart-modal")
    const cartModal = document.getElementById("cart-modal");
    if (cartModal) {
        cartModal.style.display = "none";
    }
    // Загружаем корзину из localStorage
    const cart = JSON.parse(localStorage.getItem("cart")) || [];
    // Рендерим чек на основе данных корзины
    renderReceiptItems(cart);
    // Показываем виджет
    checkoutWidget.classList.remove("hidden");
}

  // function openCheckoutWidget() {
  //     // Скрываем корзину, если она открыта (предположим, что cart-modal имеет id "cart-modal")
  //     const cartModal = document.getElementById("cart-modal");
  //     if (cartModal) {
  //         cartModal.style.display = "none";
  //     }
  //     // Загружаем корзину из localStorage
  //     const cart = JSON.parse(localStorage.getItem("cart")) || [];
  //     // Рендерим чек на основе данных корзины
  //     renderReceiptItems(cart);
  //     // Показываем виджет
  //     checkoutWidget.classList.remove("hidden");
  // }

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
          // Получаем данные покупателя
          const customerName = document.getElementById("customer-name").value.trim();
          const customerPhone = document.getElementById("customer-phone").value.trim();
          const customerAddress = document.getElementById("customer-address").value.trim();
          const customerComment = document.getElementById("customer-comment").value.trim();

          // Здесь можно добавить валидацию данных

          // Если всё ок, показываем уведомление об отправке заказа
          showNotification(`Ваш заказ отправлен! С вами свяжется менеджер для подтверждения.\n\nДанные заказа:\n${receiptItems.innerText}\nОбщая сумма: ${receiptTotal.textContent}\n\nВаши данные:\nИмя: ${customerName}\nТелефон: ${customerPhone}\nАдрес: ${customerAddress}\nКомментарий: ${customerComment}`);

          // Очистить корзину, если нужно:
          localStorage.removeItem("cart");
          // Или обновить переменную и интерфейс
          // cart = [];
          // updateCartUI();
          
          // Скрываем виджет оформления заказа
          closeCheckoutWidget();

          // Сбрасываем форму
          checkoutForm.reset();
      });
  }

  // Если нужно, можно добавить вызов renderReceiptItems() здесь,
  // чтобы при загрузке виджета сразу отобразились актуальные данные
});


document.addEventListener("DOMContentLoaded", function () {
    const commentBox = document.getElementById("customer-comment");

    commentBox.addEventListener("input", function () {
        this.style.height = "auto"; // Сбрасываем высоту перед измерением
        this.style.height = Math.min(this.scrollHeight, 300) + "px"; // Увеличиваем, но не выше 300px
    });
});
