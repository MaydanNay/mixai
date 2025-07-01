function resetEditForm() {
    if (productNameInput) productNameInput.value = "";
    if (productPriceInput) productPriceInput.value = "";
    if (productQuantityInput) productQuantityInput.value = 1;
    if (productDescInput) productDescInput.value = "";
    if (productImageInput) productImageInput.value = "";
    if (productIdInput) productIdInput.value = "";
    if (imagesPreview) imagesPreview.innerHTML = "";
    if (previewImg) {
        previewImg.src = "/mixlink/widgets/images/defult_product.svg";
        previewImg.style.display = "block";
    }
    document.getElementById("crop-image-btn").style.display = "none";
    document.getElementById("crop-image-btn").textContent = "Настроить";
    document.getElementById("add-more-images").style.display = "none";
    if (cropper) {
        cropper.destroy();
        cropper = null;
    }
    isCropping = false;
    mainImageBlob = null;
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