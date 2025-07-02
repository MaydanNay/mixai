

document.addEventListener("DOMContentLoaded", function () {
    // Инициализация модалок и загрузка товаров
    initModalHandlers();
    fetchProducts();

    // Обработчики для окна "Магазин"
    if (closeShopButton) {
        closeShopButton.addEventListener("click", closeShopModal);
    }
    if (shopModal) {
        shopModal.addEventListener("click", (e) => {
            if (e.target === shopModal) closeShopModal();
        });
    }

    // Обработчики для просмотра товара
    if (closeProductModalButton) {
        closeProductModalButton.addEventListener("click", function () {
            productModal.style.display = "none";
        });
    }
    window.addEventListener("click", function (event) {
        if (event.target === productModal) productModal.style.display = "none";
    });
    if (decreaseBtn) {
        decreaseBtn.addEventListener("click", function () {
            if (currentQuantity > 1) {
                currentQuantity--;
                quantityElem.textContent = currentQuantity;
                updateModalPrice();
            }
        });
    }
    if (increaseBtn) {
            increaseBtn.addEventListener("click", function () {
                currentQuantity++;
                quantityElem.textContent = currentQuantity;
                updateModalPrice();
            });
    }
    if (addToCartBtn) {
        addToCartBtn.addEventListener("click", function () {
            if (currentProduct) {
                const existingProduct = cart.find(item => item.name === currentProduct.name);
                if (existingProduct) existingProduct.quantity += currentQuantity;
                else cart.push({ ...currentProduct, quantity: currentQuantity });
                localStorage.setItem("cart", JSON.stringify(cart));
                showNotification(`Товар "${currentProduct.name}" добавлен в корзину!`);
                productModal.style.display = "none";
                updateCartUI();
            }
        });
    }


    // Обработчики загрузки и обрезки изображений
    productImageInput.onchange = () => {
        Array.from(productImageInput.files).forEach(file => allFiles.push(URL.createObjectURL(file)));
        renderThumbnails();
        previewImg.src = allFiles[0];
        previewImg.style.display = 'block';
        cropImageBtn.style.display = addMoreBtn.style.display = 'inline-block';
        productImageInput.value = "";
        if (cropper) { cropper.destroy(); cropper = null; }
        isCropping = false;
        mainImageBlob = null;
        cropImageBtn.textContent = "Настроить";
    };
    cropImageBtn.onclick = () => {
        if (!isCropping) {
            previewLabel.removeAttribute("for");
            addMoreBtn.disabled = true;
            cropper = new Cropper(previewImg, {
                aspectRatio: 1,
                viewMode: 2,
                dragMode: 'none',
                movable: false,
                scalable: false,
                zoomable: false,
                rotatable: false,
                cropBoxMovable: true,
                cropBoxResizable: true,
                toggleDragModeOnDblclick: false,
                ready() { this.setCropBoxData({ width: 380, height: 300 }); }
            });
            cropImageBtn.textContent = "Сохранить";
            isCropping = true;
        } else {
            cropper.getCroppedCanvas().toBlob(blob => {
                mainImageBlob = blob;
                cropper.destroy();
                cropper = null;
                previewLabel.setAttribute("for", "product-image-input");
                addMoreBtn.disabled = false;
                cropImageBtn.textContent = "Настроить";
                isCropping = false;
            }, 'image/png');
        }
    };
    addMoreBtn.onclick = () => productImageInput.click();


    // Обработчики для редактирования товара
    if (closeEditModalButton) {
        closeEditModalButton.addEventListener("click", function () {
            editProductModal.style.display = "none";
            resetEditForm();
            if (cropper) cropper.destroy(); cropper = null;
            currentEditIndex = null;
        });
    }

    // Обработчики для сохранения товара
    if (saveProductButton) {
        saveProductButton.addEventListener("click", async function () {
            const productId = editProductModal.dataset.productId || null;
            const name = productNameInput.value.trim();
            if (!name) { showNotification("Введите название товара / услуги"); return; }
            const price = parseFloat(productPriceInput.value.trim()) || 0;
            if (price <= 0) { showNotification("Укажите стоимость товара / услуги"); return; }
            const quantity = parseInt(productQuantityInput.value.trim(), 10) || 1;
            if (quantity <= 0) { showNotification("Количество должно быть не меньше 1"); return; }
            const description = productDescInput.value.trim();

            const formData = new FormData();
            if (productId) formData.append('product_id', productId);
            formData.append('product_name', name);
            formData.append('product_price', price);
            formData.append('product_quantity', quantity);
            formData.append('product_description', description);
            
            if (cropper) {
                cropper.getCroppedCanvas().toBlob(blob => {
                    formData.append("product_images", blob, "cropped_image.png");
                    Array.from(productImageInput.files).forEach(file => formData.append("product_images", file));
                    saveProduct(formData);
                }, 'image/png');
            } else if (productImageInput.files.length) {
                Array.from(productImageInput.files).forEach(file => formData.append("product_images", file));
                saveProduct(formData);
            } else {
                saveProduct(formData);
            }
            showNotification(productId ? "Товар обновлен!" : "Товар добавлен!");
        });
    }

    // Обработчики для удаления товара
    if (deleteButton) {
        deleteButton.addEventListener("click", async function () {
            const productId = editProductModal.dataset.productId;
            if (!productId) { showNotification("Продукт не найден для удаления"); return; }
            deleteProduct(productId)
        });
    }
});
