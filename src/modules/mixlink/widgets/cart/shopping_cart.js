document.addEventListener("DOMContentLoaded", function () {
    const cartModal = document.getElementById("cart-modal");
    const cartButton = document.getElementById("cart-button");
    const closeCartModal = document.getElementById("close-cart-modal");

    // Открытие корзины по клику на иконку
    cartButton.addEventListener("click", function () {
        openCart();
    });

    // Закрытие корзины по клику на кнопку закрытия
    closeCartModal.addEventListener("click", function () {
        closeCart();
    });

    // Закрытие корзины при клике вне контента
    cartModal.addEventListener("click", function (event) {
        if (event.target === cartModal) {
            closeCart();
        }
    });

    function openCart() {
        cartModal.classList.add("visible");
    }

    function closeCart() {
        cartModal.classList.remove("visible");
    }
});



function truncateTitles() {
    document.querySelectorAll(".cart-item-title").forEach(title => {
        let words = title.textContent.split(" ");
        title.textContent = "";
        for (let i = 0; i < words.length; i++) {
            title.textContent += (i > 0 ? " " : "") + words[i];
            if (title.scrollHeight > title.clientHeight) {
                title.textContent = title.textContent.trim() + "...";
                break;
            }
        }
    });
}

// Запускаем при обновлении корзины
function updateCartUI() {
    // Твой существующий код обновления корзины...
    
    // Ограничение количества строк в названиях товаров
    setTimeout(truncateTitles, 50);
}
