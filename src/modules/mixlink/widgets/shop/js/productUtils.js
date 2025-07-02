function resetEditForm() {
    // Текстовые поля, скрытые инпуты и превью
    if (productNameInput) productNameInput.value = "";
    if (productPriceInput) productPriceInput.value = "";
    if (productQuantityInput) productQuantityInput.value = 1;
    if (productDescInput) productDescInput.value = "";
    if (productImageInput) productImageInput.value = "";
    if (productIdInput) productIdInput.value = "";

    // Превью нескольких миниатюр
    if (imagesPreview) imagesPreview.innerHTML = "";

    // «Главное» превью - возвращаем дефолт
    if (previewImg) {
        previewImg.src = "/mixlink/widgets/images/defult_product.svg";
        previewImg.style.display = "block";
    }

    // Прячем кнопки
    if (cropImageBtn) cropImageBtn.style.display = "none";
    // if (cropImageBtn) cropImageBtn.textContent = "Настроить";
    if (addMoreBtn) addMoreBtn.style.display   = "none";

    // Сброс внешнего состояния обрезки
    if (cropper) {
        cropper.destroy();
        cropper = null;
    }
    isCropping = false;
    mainImageBlob = null;
    originalImageURL = null;
    allFiles = [];
}

// Функция для проверки состояния пустого магазина
function checkEmptyState() {
    if (emptyShopMessage) {
        emptyShopMessage.style.display = products.length === 0 ? "block" : "none";
    }
}

// Функция для обновления итоговой цены в модальном окне товара
function updateModalPrice() {
    if (currentProduct && priceElem) {
        const price = isNaN(Number(currentProduct.price)) ? 0 : Number(currentProduct.price);
        const finalPrice = price * currentQuantity;
        priceElem.textContent = `${finalPrice.toLocaleString()} ₸`;
    }
}