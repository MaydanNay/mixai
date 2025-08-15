document.addEventListener("DOMContentLoaded", async () => {
    // Инициализация модалок и загрузка товаров
    initModalHandlers();
    await fetchProducts();
    initProductModalHandlers();

    const shopItemsContainer = document.getElementById('shop-items');
    if (shopItemsContainer) {
    Sortable.create(shopItemsContainer, {
            animation: 300,
            handle: '.drag-handle',
            draggable: '.shop-item',
            onEnd: evt => {
                // Переставляем в массиве
                const [moved] = products.splice(evt.oldIndex, 1);
                products.splice(evt.newIndex, 0, moved);
                products.forEach((p, idx) => p.order = idx);
                updateProductList();
                saveOrderOnServer(products.map(p => p.id));
            }
        });
    }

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
        const files = Array.from(shopEditorImageInput.files);
        const validExt = /\.(jpe?g|png)$/i;

        files.forEach(file => {
            if (!validExt.test(file.name)) {
                showNotification('Формат изображения может быть только JPG, JPEG или PNG.', 'error');
                return;
            }
            // А иначе - создаём preview
            const url = URL.createObjectURL(file);
            allFiles.push({ id: null, url, file });
        });

        if (allFiles.length) {
            // Обновляем главное превью только если есть хоть один валидный файл
            shopEditorPreviewImg.src = allFiles[0].url;
            shopEditorPreviewImg.style.display = "block";
            shopEditorAddMoreBtn.style.display = 'inline-block';
        }
        renderThumbnails();
        shopEditorImageInput.value = "";
    });
   shopEditorAddMoreBtn.addEventListener("click", () => shopEditorImageInput.click());

    // Обработчики для редактирования товара
    if (closeEditBtn) {
        closeEditBtn.addEventListener("click", () => {
            shopEditorModal.style.display = "none";
            resetEditForm();
            currentEditIndex = null;
        });
    }

    // Обработчики для сохранения товара
    let isSaving = false;
    if (shopEditorSaveButton) {
        shopEditorSaveButton.addEventListener("click", async () => {
            const name = shopEditProductName.value.trim();
            if (!name) { 
                showNotification("Введите название товара / услуги"); 
                return; 
            }

            const price = parseFloat(shopEditProductPrice.value.trim()) || 0;
            if (price <= 0) { 
                showNotification("Укажите стоимость товара / услуги"); 
                return; 
            }

            const quantity = parseInt(shopEditProductQuantity.value.trim(), 10) || 1;
            if (quantity <= 0) { 
                showNotification("Количество должно быть не меньше 1"); 
                return; 
            }

            const description = shopEditProductDesc.value.trim();
            if (description.length > 500) {
                showNotification("Описание не должно превышать 500 символов");
                return;
            }

            // 2) Блокируем повторные клики
            if (isSaving) return;
            isSaving = true;
            shopEditorSaveButton.disabled = true;

            // 3) Собираем форму
            const formData = new FormData();
            const productId = shopEditorModal.dataset.productId || null;
            if (productId) formData.append('product_id', productId);
            formData.append('product_name', name);
            formData.append('product_price', price);
            formData.append('product_quantity', quantity);
            formData.append('product_description', description);

            // 4) Загрузка
            await handlePlainAndSave(formData);

            // 5) Снятие блокировки и закрытие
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