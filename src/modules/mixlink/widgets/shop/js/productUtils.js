// Функция для сброса формы редактирования товара
function resetEditForm() {
    const productIdInput       = document.getElementById("product-id");
    const productNameInput     = document.getElementById("product-name");
    const productPriceInput    = document.getElementById("product-price");
    const productQuantityInput = document.getElementById("product-quantity");
    const productDescInput     = document.getElementById("product-description");
    const previewImg           = document.getElementById("preview-img");
    const productImageInput    = document.getElementById("product-image-input");

    if (productNameInput) {
        productNameInput.value = "";
    } else {
        console.error("Элемент с id 'product-name' не найден");
    }

    if (productPriceInput) {
        productPriceInput.value = "";
    } else {
        console.error("Элемент с id 'product-price' не найден");
    }

    if (productQuantityInput) {
        productQuantityInput.value = "";
    } else {
        console.error("Элемент с id 'product-quantity' не найден");
    }

    if (productDescInput) {
        productDescInput.value = "";
    } else {
        console.error("Элемент с id 'product-description' не найден");
    }

    if (previewImg) {
        previewImg.src = "/mixlink/widgets/images/defult_product.svg";
    } else {
        console.error("Элемент с id 'preview-img' не найден");
    }

    if (productImageInput) {
        productImageInput.value = "";
    } else {
        console.error("Элемент с id 'product-image-input' не найден");
    }

    if (productIdInput) {
        productIdInput.value = "";
    } else {
        console.error("Элемент с id 'product-id' не найден");
    }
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

// Функция для обновления итоговой цены в модальном окне товара
function updateModalPrice() {
    const priceElem = document.getElementById("modal-product-price");
    if (currentProduct && priceElem) {
        const price = isNaN(Number(currentProduct.price)) ? 0 : Number(currentProduct.price);
        const finalPrice = price * currentQuantity;
        priceElem.textContent = `${finalPrice.toLocaleString()} ₸`;
    }
}