// Функция для сброса формы редактирования товара
function resetEditForm() {
    if (productNameInput) productNameInput.value = "";
    if (productPriceInput) productPriceInput.value = "";
    if (productQuantityInput) productQuantityInput.value = 1;
    if (productDescInput) productDescInput.value = "";
    if (previewImg) previewImg.src = "/mixlink/widgets/images/defult_product.svg";
    if (productImageInput) productImageInput.value = "";
    if (productIdInput) productIdInput.value = "";

    const imagesPreview = document.getElementById("images-preview");
    if (imagesPreview) imagesPreview.innerHTML = ""; // Очищаем превью
}

// Функция для проверки состояния пустого магазина
const emptyShopMessage = document.getElementById("empty-shop-message");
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