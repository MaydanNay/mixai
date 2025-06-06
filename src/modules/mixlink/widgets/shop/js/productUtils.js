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







// Функция для сброса формы редактирования товара
function resetEditForm() {
    productNameInput.value     = "";
    productPriceInput.value    = "";
    productQuantityInput.value = "";
    productDescInput.value     = "";
    previewImg.src             = "/mixlink/widgets/images/defult_product.svg";
    productImageInput.value    = "";
    productIdInput.value       = "";
}

// Функция для отображения уведомления
function showNotification(message) {
    const notificationContainer = document.querySelector(".notification-container") || createNotificationContainer();
    const notification = document.createElement("div");
    notification.classList.add("notification");
    notification.innerHTML = `
        ${message}
        <button class="close-btn">×</button>
    `;
    notificationContainer.appendChild(notification);

    notification.querySelector(".close-btn").addEventListener("click", function () {
        notification.remove();
    });

    setTimeout(() => {
        notification.remove();
    }, 3000);
}

// Функция для создания контейнера уведомлений
function createNotificationContainer() {
    const container = document.createElement("div");
    container.classList.add("notification-container");
    document.body.appendChild(container);
    return container;
}

// Функция для проверки состояния пустого магазина
function checkEmptyState() {
    if (emptyShopMessage) {
        emptyShopMessage.style.display = products.length === 0 ? "block" : "none";
    }
}

// Функция для обновления итоговой цены в модальном окне покупки
function updateModalPrice() {
    const priceElem = document.getElementById("modal-product-price");
    if (currentProduct && priceElem) {
        const price = isNaN(Number(currentProduct.price)) ? 0 : Number(currentProduct.price);
        const finalPrice = price * currentQuantity;
        priceElem.textContent = `${finalPrice.toLocaleString()} ₸`;
    }
}
