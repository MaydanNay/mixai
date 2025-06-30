document.addEventListener("DOMContentLoaded", () => {
    // Элементы для магазина
    const shopModal = document.getElementById("modal-shop-modal");
    if (!shopModal) console.error("Элемент #modal-shop-modal не найден");
    const closeShopButton = shopModal ? shopModal.querySelector('.close-modal-button') : null;

    const shopWidget = document.querySelector('.widget[data-type="shop"]');
    const shopItemsContainer = document.getElementById("shop-items");
    const shopContentContainer = document.querySelector(".shop-content");
    const emptyShopMessage = document.getElementById("empty-shop-message");

    // Элементы для редактирования/добавления товара
    const editProductModal = document.getElementById("edit-product-modal");
    const closeEditModalButton = editProductModal ? editProductModal.querySelector(".close-modal") : null;
    const saveProductButton = editProductModal ? editProductModal.querySelector("#save-product") : null;
    const productIdInput = document.getElementById("product-id");
    const productNameInput = document.getElementById("product-name");
    const productPriceInput = document.getElementById("product-price");
    const productQuantityInput = document.getElementById("product-quantity");
    const productDescInput = document.getElementById("product-description");
    const productImageInput = document.getElementById("product-image-input");
    const previewImg = document.getElementById("preview-img");

    // Элементы для просмотра товара (модальное окно товара)
    const productModal = document.getElementById("product-modal");
    const closeProductModalButton = document.getElementById("close-modal");
    const decreaseBtn = document.getElementById("decrease");
    const increaseBtn = document.getElementById("increase");
    const quantityElem = document.getElementById("quantity");
    const addToCartBtn = productModal ? productModal.querySelector(".add-to-cart") : null;
    const deleteButton = editProductModal ? editProductModal.querySelector(".delete-button") : null;

    const priceElem = document.getElementById("modal-product-price");
    const deleteBtn = editProductModal.querySelector("#delete-button");


    // Список всех элементов и их имён
    const elementsToCheck = {
        shopModal, shopWidget, closeShopButton, shopItemsContainer, shopContentContainer, emptyShopMessage,
        editProductModal, closeEditModalButton, saveProductButton, productIdInput, productNameInput, productPriceInput,
        productQuantityInput, productDescInput, productImageInput, previewImg, productModal, closeProductModalButton,
        decreaseBtn, increaseBtn, quantityElem, addToCartBtn, deleteButton, priceElem, deleteBtn
    };

    // Функция проверки
    function validateElements(elementsMap) {
        Object.entries(elementsMap).forEach(([name, el]) => {
            if (!el) {
                console.error(`Ошибка: элемент "${name}" не найден в DOM.`);
            }
        });
    }
    validateElements(elementsToCheck);
});
