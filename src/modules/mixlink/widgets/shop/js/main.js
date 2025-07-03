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
                formData.append("existing_image_ids[]", item.id);
            }
        });

        await saveProduct(formData);
        showNotification(formData.get("product_id") ? "Товар обновлен!" : "Товар добавлен!");
    }

    // Обработчики загрузки и обрезки изображений
    productImageInput.addEventListener("change", () => {
        Array.from(productImageInput.files).forEach(file => {
            const url = URL.createObjectURL(file);
            allFiles.push({ id: null, url, file });
        });
        renderThumbnails();

        // Обновляем главное превью
        previewImg.src = allFiles[0].url;
        // previewImg.style.display = 'block';

        // Показываем кнопку «Загрузить еще»
        addMoreBtn.style.display = 'inline-block';
        
        // Сбрасываем input
        productImageInput.value = "";
    });
   addMoreBtn.addEventListener("click", () => productImageInput.click());

    // Обработчики для редактирования товара
    if (closeEditModalButton) {
        closeEditModalButton.addEventListener("click", function () {
            editProductModal.style.display = "none";
            resetEditForm();
            currentEditIndex = null;
        });
    }

    // Обработчики для сохранения товара
    let isSaving = false;
    if (saveProductButton) {
        saveProductButton.addEventListener("click", async () => {
            if (isSaving) return;
            isSaving = true;
            saveProductButton.disabled = true;

            const formData = new FormData();
            const productId = editProductModal.dataset.productId || null;
            if (productId) formData.append('product_id', productId);

            const name = productNameInput.value.trim();
            if (!name) { showNotification("Введите название товара / услуги"); return; }
            formData.append('product_name', name);

            const price = parseFloat(productPriceInput.value.trim()) || 0;
            if (price <= 0) { showNotification("Укажите стоимость товара / услуги"); return; }
            formData.append('product_price', price);

            const quantity = parseInt(productQuantityInput.value.trim(), 10) || 1;
            if (quantity <= 0) { showNotification("Количество должно быть не меньше 1"); return; }
            formData.append('product_quantity', quantity);

            const description = productDescInput.value.trim();
            formData.append('product_description', description);
            
            await handlePlainAndSave(formData);
            isSaving = false;
            saveProductButton.disabled = false;
            editProductModal.style.display = "none";
            resetEditForm();
        });
    }

    // Обработчики для удаления товара
    if (deleteButton) {
        deleteButton.addEventListener("click", () => {
            const productId = editProductModal.dataset.productId;
            if (!productId) { showNotification("Продукт не найден для удаления"); return; }
            deleteProduct(productId)
        });
    }
});
