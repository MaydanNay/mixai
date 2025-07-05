document.addEventListener("DOMContentLoaded", () => {
    const cartButton = document.getElementById("cart-button"); // Иконка корзины
    const cartCount = document.getElementById("cart-count"); // Счетчик товаров
    const cartModal = document.getElementById("cart-modal"); // Модальное окно корзины
    const cartItemsContainer = document.getElementById("cart-items-container"); // Контейнер для товаров в корзине
    const cartTotalPrice = document.getElementById("cart-total-price"); // Итоговая сумма
    const closeCartButton = document.getElementById("close-cart-modal"); // Кнопка закрытия корзины
    const addToCartButtons = document.querySelectorAll(".add-to-cart"); // Все кнопки "Добавить в корзину"

    let cart = JSON.parse(localStorage.getItem("cart")) || []; // Загружаем корзину из localStorage

    function updateCartUI() {
        console.log("🛒 Обновление корзины. Текущие товары:", cart);
        
        // Обновляем общий счетчик товаров
        cartCount.textContent = cart.reduce((sum, item) => sum + item.quantity, 0);
        cartButton.parentElement.style.display = cart.length > 0 ? "flex" : "none";
        
        // Создаем фрагмент для оптимизации вставки элементов в DOM
        const fragment = document.createDocumentFragment();
        let totalPrice = 0;
        
        cart.forEach((item, index) => {
            // Приводим цену к числу
            const itemPrice = parseFloat(item.price) || 0;
            const itemTotalPrice = itemPrice * item.quantity;
            totalPrice += itemTotalPrice;
        
            // Создаем элемент товара
            const cartItem = document.createElement("div");
            cartItem.classList.add("cart-item");
            cartItem.innerHTML = `
                <img src="${item.image}" alt="${item.name || "Товар"}" class="cart-item-image">
                <div class="cart-item-info">
                    <button class="remove-from-cart" data-index="${index}">×</button>
                    <p class="cart-item-title">${item.name || "Без названия"}</p>
                    <p class="cart-item-price" data-price="${itemPrice}"> 1 x ${itemPrice.toLocaleString()} ₸</p>
                    <p class="cart-item-total-price">${itemTotalPrice.toLocaleString()} ₸</p>
                <div class="cart-item-controls">
                    <button class="decrease-quantity" data-index="${index}" data-price="${itemPrice}">-</button>
                    <span class="cart-quantity" data-index="${index}">${item.quantity}</span>
                    <button class="increase-quantity" data-index="${index}" data-price="${itemPrice}">+</button>
                </div>
                </div>
            `;
        
            fragment.appendChild(cartItem);
        });
        
        // Очищаем контейнер и вставляем новый контент разом
        cartItemsContainer.innerHTML = "";
        cartItemsContainer.appendChild(fragment);
        
        // cartTotalPrice.textContent = `${totalPrice.toFixed(2)} ₸`; // Округляем итоговую сумму до двух знаков
        // cartTotalPrice.textContent = `${Math.round(totalPrice)} ₸`; // Округляем итоговую сумму до целого числа
        cartTotalPrice.textContent = `${Math.round(totalPrice).toLocaleString()} ₸`; // Округляем итоговую сумму до целого числа и форматируем
        localStorage.setItem("cart", JSON.stringify(cart));
      }
      

    function addToCart(event) {
        const button = event.target.closest(".add-to-cart");
        if (!button) return;
    
        const productModal = button.closest(".product-modal-content");
        const name = productModal.querySelector("#modal-product-title").textContent;
        const image = productModal.querySelector("#image-gallery img")?.src || "/mixlink/widgets/images/defult_product.svg";
        const quantity = parseInt(productModal.querySelector("#quantity").textContent);
    
        let priceElement = productModal.querySelector("#modal-product-price");
        let unitPrice = parseFloat(priceElement?.getAttribute("data-price")) || parseFloat(priceElement?.textContent) || 0;
    
        // console.log(`🎯 Добавляем товар: ${name}, 1 x : ${unitPrice} ₸, Количество: ${quantity}`);
        // console.log("🔍 Проверка блока цены:", priceElement?.outerHTML);
    
        if (!unitPrice) {
            console.error("🚨 Ошибка! Неверная цена товара:", unitPrice);
        }
    
        const existingProduct = cart.find(item => item.name === name);
        if (existingProduct) {
            existingProduct.quantity += quantity;
        } else {
            cart.push({ name, price: unitPrice, image, quantity });
        }
    
        updateCartUI();
    }
    
    // Удаление товара
function removeFromCart(event) {
    if (event.target.classList.contains("remove-from-cart")) {
        const index = parseInt(event.target.dataset.index);
        cart.splice(index, 1);
        localStorage.setItem("cart", JSON.stringify(cart)); // ✅ Сохранение
        updateCartUI();
    }
}

// Увеличение количества
function increaseQuantity(event) {
    if (event.target.classList.contains("increase-quantity")) {
        const index = parseInt(event.target.dataset.index);
        cart[index].quantity += 1;
        localStorage.setItem("cart", JSON.stringify(cart)); // ✅ Сохранение
        updateCartUI();
    }
}

// Уменьшение количества
function decreaseQuantity(event) {
    if (event.target.classList.contains("decrease-quantity")) {
        const index = parseInt(event.target.dataset.index);
        if (cart[index].quantity > 1) {
            cart[index].quantity -= 1;
        } // Если количество уже 1, просто не уменьшаем его дальше
        localStorage.setItem("cart", JSON.stringify(cart)); // ✅ Сохранение
        updateCartUI();
    }
}

    // Открытие и закрытие корзины
    cartButton.addEventListener("click", () => {
        cartModal.style.display = "block";
    });

    closeCartButton.addEventListener("click", () => {
        cartModal.style.display = "none";
    });

    // Навешиваем обработчики на кнопки "Добавить в корзину"
    addToCartButtons.forEach(button => {
        button.addEventListener("click", addToCart);
    });

    // Навешиваем обработчик на контейнер корзины для удаления и изменения количества товаров
    cartItemsContainer.addEventListener("click", event => {
        removeFromCart(event);
        increaseQuantity(event);
        decreaseQuantity(event);
    });

    // Загружаем корзину при загрузке страницы
    updateCartUI();
});


document.querySelectorAll(".product-card").forEach(card => {
    card.addEventListener("click", function () {
        // Получаем данные о товаре
        let productImage = card.querySelector(".product-image").src; 
        let productName = card.querySelector(".product-name").textContent;
        let productDescription = card.querySelector(".product-description").textContent;
        let productPrice = card.getAttribute("data-price"); 

        // Заполняем модальное окно данными
        document.getElementById("modal-product-image").src = productImage;
        document.getElementById("modal-product-title").textContent = productName;
        document.getElementById("modal-product-description").textContent = productDescription;
        document.getElementById("modal-product-price").textContent = parseFloat(productPrice).toLocaleString() + "₸";

        // Показываем модалку
        document.getElementById("product-modal").style.display = "block";
    });
});

document.querySelectorAll(".shop-item").forEach(card => {
    card.addEventListener("click", function () {
        // Получаем данные о товаре из атрибутов и дочерних элементов
        let productImage = card.querySelector(".product-image img").src; // Изображение внутри .product-image
        let productName = card.querySelector(".product-info p").textContent; // Название товара
        let productDescription = card.getAttribute("data-description"); // Описание из атрибута
        let productPrice = card.getAttribute("data-price"); // Цена из атрибута

        // Заполняем модальное окно данными
        // document.getElementById("modal-product-image").src = productImage;
        // document.getElementById("modal-product-title").textContent = productName;
        // document.getElementById("modal-product-description").textContent = productDescription;
        // document.getElementById("modal-product-price").textContent = parseFloat(productPrice).toLocaleString() + " ₸";
        // document.getElementById("modal-product-price").setAttribute("data-price", productPrice);

        document.getElementById("main-preview").src = productImage;
        document.getElementById("modal-product-title").textContent = productName;
        document.getElementById("modal-product-description").textContent = productDescription;
        document.getElementById("modal-product-price").textContent = parseFloat(productPrice).toLocaleString() + " ₸";
        document.getElementById("modal-product-price").setAttribute("data-price", productPrice);

        // Показываем модальное окно
        document.getElementById("product-modal").style.display = "block";
    });
});

// Закрытие модального окна
document.getElementById("close-modal").addEventListener("click", function () {
    document.getElementById("product-modal").style.display = "none";
});