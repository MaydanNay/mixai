// // Функция для сброса формы редактирования товара
// function resetEditForm() {
//     productNameInput.value = "";
//     productPriceInput.value = "";
//     productDescInput.value = "";
//     previewImg.src = "/mixlink/widgets/images/defult_product.svg";
//     productImageInput.value = "";
// }

// // Функция для отображения уведомления
// function showNotification(message) {
//     const notificationContainer = document.querySelector(".notification-container") || createNotificationContainer();
//     const notification = document.createElement("div");
//     notification.classList.add("notification");
//     notification.innerHTML = `
//         ${message}
//         <button class="close-btn">×</button>
//     `;
//     notificationContainer.appendChild(notification);

//     notification.querySelector(".close-btn").addEventListener("click", function () {
//         notification.remove();
//     });

//     setTimeout(() => {
//         notification.remove();
//     }, 3000);
// }

// // Функция для создания контейнера уведомлений
// function createNotificationContainer() {
//     const container = document.createElement("div");
//     container.classList.add("notification-container");
//     document.body.appendChild(container);
//     return container;
// }

// // Функция для проверки состояния пустого магазина
// function checkEmptyState() {
//     if (emptyShopMessage) {
//         emptyShopMessage.style.display = products.length === 0 ? "block" : "none";
//     }
// }

// // Функция для обновления итоговой цены в модальном окне товара
// function updateModalPrice() {
//     const priceElem = document.getElementById("modal-product-price");
//     if (currentProduct && priceElem) {
//         const price = isNaN(Number(currentProduct.price)) ? 0 : Number(currentProduct.price);
//         const finalPrice = price * currentQuantity;
//         priceElem.textContent = `${finalPrice.toLocaleString()} ₸`;
//     }
// }







// Сбрасывает форму редактирования товара
function resetEditForm() {
  // Перед этим убедитесь, что productNameInput, productPriceInput, productQuantityInput,
  // productDescInput, previewImg, productImageInput и productIdInput !== null
  if (productNameInput) {
    productNameInput.value = "";
  }
  if (productPriceInput) {
    productPriceInput.value = "";
  }
  if (productQuantityInput) {
    productQuantityInput.value = "";
  }
  if (productDescInput) {
    productDescInput.value = "";
  }
  if (previewImg) {
    previewImg.src = "/mixlink/widgets/images/defult_product.svg";
  }
  if (productImageInput) {
    productImageInput.value = "";
  }
  if (productIdInput) {
    productIdInput.value = "";
  }
}

// Показать уведомление
function showNotification(message) {
  const container = document.querySelector(".notification-container") || createNotificationContainer();
  const notification = document.createElement("div");
  notification.classList.add("notification");
  notification.innerHTML = `
    ${message}
    <button class="close-btn">×</button>
  `;
  container.appendChild(notification);

  notification.querySelector(".close-btn").addEventListener("click", () => {
    notification.remove();
  });
  setTimeout(() => notification.remove(), 3000);
}

// Создать контейнер для уведомлений, если его нет
function createNotificationContainer() {
  const c = document.createElement("div");
  c.classList.add("notification-container");
  document.body.appendChild(c);
  return c;
}

// Показать или скрыть сообщение «корзина пуста»
function checkEmptyState() {
  if (emptyShopMessage) {
    emptyShopMessage.style.display = products.length === 0 ? "block" : "none";
  }
}

// Обновляет итоговую цену в модалке просмотра товара
function updateModalPrice() {
  const priceElem = document.getElementById("modal-product-price");
  if (currentProduct && priceElem) {
    const price = isNaN(Number(currentProduct.price)) ? 0 : Number(currentProduct.price);
    const finalPrice = price * currentQuantity;
    priceElem.textContent = `${finalPrice.toLocaleString()} ₸`;
  }
}

