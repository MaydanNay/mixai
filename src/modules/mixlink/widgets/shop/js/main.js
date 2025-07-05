document.addEventListener("DOMContentLoaded", function () {
    // Инициализация модалок и загрузка товаров
    initModalHandlers();
    fetchProducts();
    initProductModalHandlers();

    // Обработчики для окна "Магазин"
    if (closeShopButton) {
        closeShopButton.addEventListener("click", closeShopModal);
    }
    if (shopModal) {
        shopModal.addEventListener("click", (e) => {
            if (e.target === shopModal) closeShopModal();
        });
    }

    // Закрытие модалки просмотра товара по клику вне контента
    window.addEventListener("click", function (event) {
        if (event.target === productModal) productModal.style.display = "none";
    });

    async function handlePlainAndSave(formData) {
        allFiles.forEach(item => {
            if (item.file) {
                formData.append("product_images", item.file);
            } else if (item.id) {
                formData.append("existing_image_ids", item.id);
            }
        });

        await saveProduct(formData);
        showNotification(formData.get("product_id") ? "Товар обновлен!" : "Товар добавлен!");
    }

    // Обработчики загрузки и обрезки изображений
    shopEditorImageInput.addEventListener("change", () => {
        Array.from(shopEditorImageInput.files).forEach(file => {
            const url = URL.createObjectURL(file);
            allFiles.push({ id: null, url, file });
        });
        renderThumbnails();

        // Обновляем главное превью
        shopEditorPreviewImg.src = allFiles[0].url;

        // Показываем кнопку «Загрузить еще»
        shopEditorAddMoreBtn.style.display = 'inline-block';
        
        // Сбрасываем input
        shopEditorImageInput.value = "";
    });
   shopEditorAddMoreBtn.addEventListener("click", () => shopEditorImageInput.click());

    // Обработчики для редактирования товара
    if (shopEditorCloseButton) {
        shopEditorCloseButton.addEventListener("click", function () {
            shopEditorModal.style.display = "none";
            resetEditForm();
            currentEditIndex = null;
        });
    }

    // Обработчики для сохранения товара
    let isSaving = false;
    if (shopEditorSaveButton) {
        shopEditorSaveButton.addEventListener("click", async () => {
            if (isSaving) return;
            isSaving = true;
            shopEditorSaveButton.disabled = true;

            const formData = new FormData();
            const productId = shopEditorModal.dataset.productId || null;
            if (productId) formData.append('product_id', productId);

            const name = shopEditProductName.value.trim();
            if (!name) { showNotification("Введите название товара / услуги"); return; }
            formData.append('product_name', name);

            const price = parseFloat(shopEditProductPrice.value.trim()) || 0;
            if (price <= 0) { showNotification("Укажите стоимость товара / услуги"); return; }
            formData.append('product_price', price);

            const quantity = parseInt(shopEditProductQuantity.value.trim(), 10) || 1;
            if (quantity <= 0) { showNotification("Количество должно быть не меньше 1"); return; }
            formData.append('product_quantity', quantity);

            const description = shopEditProductDesc.value.trim();
            formData.append('product_description', description);
            
            await handlePlainAndSave(formData);
            isSaving = false;
            shopEditorSaveButton.disabled = false;
            shopEditorModal.style.display = "none";
            resetEditForm();
        });
    }

    // Обработчики для удаления товара
    if (shopEditorDeleteButton) {
        shopEditorDeleteButton.addEventListener("click", () => {
            const productId = shopEditorModal.dataset.productId;
            if (!productId) { showNotification("Продукт не найден для удаления"); return; }
            deleteProduct(productId)
        });
    }
});
