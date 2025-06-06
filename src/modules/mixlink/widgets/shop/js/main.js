document.addEventListener("DOMContentLoaded", function () {
    // Функция для получения продуктов с backend
    async function fetchProducts() {
        try {
            const response = await fetch('/mixlink/products/', {
                method: 'GET',
                headers: {'Content-Type': 'application/json'},
            });
            if (!response.ok) {
                if (response.status === 401) {
                    showNotification('Пожалуйста, войдите в систему');
                } else {
                    throw new Error('Ошибка при загрузке продуктов');
                }
            }
            const data = await response.json();
            products = data.products || [];
            updateProductList();
        } catch (error) {
            console.error('Ошибка:', error);
            showNotification('Не удалось загрузить продукты');
        }
    }

    // Вызываем загрузку продуктов при старте
    fetchProducts();

    // Инициализация обработчиков событий для магазина
    if (shopWidget) {
        shopWidget.addEventListener("click", openShopModal);
    }
    if (closeShopButton) {
        closeShopButton.addEventListener("click", closeShopModal);
    }
    if (shopModal) {
        shopModal.addEventListener("click", (e) => {
            if (e.target === shopModal) {
                closeShopModal();
            }
        });
    }

    // Обработчики для модального окна товара
    if (closeProductModalButton) {
            closeProductModalButton.addEventListener("click", function () {
            productModal.style.display = "none";
        });
    }
    window.addEventListener("click", function (event) {
        if (event.target === productModal) {
            productModal.style.display = "none";
        }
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

    // Обработчики для редактирования товаров
    if (closeEditModalButton) {
        closeEditModalButton.addEventListener("click", function () {
            editProductModal.style.display = "none";
            resetEditForm();
            currentEditIndex = null;
        });
    }
    productImageInput.addEventListener("change", function () {
        const file = productImageInput.files[0];
        if (file) {
            const reader = new FileReader();
            reader.onload = function (event) {
                previewImg.src = event.target.result;
            };
            reader.readAsDataURL(file);
        }
    });

    if (saveProductButton) {
        saveProductButton.addEventListener("click", async function () {
            console.log("saveProductButton clicked");
            
            const name = productNameInput.value.trim();
            const price = parseFloat(productPriceInput.value.trim()) || 0;
            const quantity = parseInt(document.getElementById("product-quantity").value.trim()) || 1;
            const description = productDescInput.value.trim();
            const productId = editProductModal.dataset.productId || null;
            const productImageFile = productImageInput.files[0];

            if (!name) {
                showNotification("Введите название товара / услуги");
                return;
            }
            if (price <= 0) {
                showNotification("Укажите стоимость товара / услуги");
                return;
            }
            if (quantity <= 0) { 
                showNotification("Количество должно быть больше 0"); 
                return; 
            }

            const formData = new FormData();
            formData.append('product_name', name);
            formData.append('product_price', price);
            formData.append('product_quantity', quantity);
            formData.append('product_description', description);
            if (productId) formData.append('product_id', productId);
            if (productImageFile) formData.append('product_image', productImageFile);

            try {
                const response = await fetch('/mixlink/products/save', {
                    method: 'POST',
                    body: formData,
                    credentials: 'include'
                });
                if (!response.ok) {
                    if (response.status === 401) {
                        showNotification('Пожалуйста, войдите в систему');
                    } else {
                        throw new Error('Ошибка при сохранении продукта');
                    }
                }
                const data = await response.json();
                products = data.products || [];
                updateProductList();
                showNotification(productId ? "Товар обновлен!" : "Товар добавлен!");
                editProductModal.style.display = "none";
                resetEditForm();
                currentEditIndex = null;

                // ПЕРЕКЛЮЧАЕМСЯ на таб “shop”
                if (typeof changeTab === "function") {
                    changeTab("shop");
                }
            } catch (error) {
                console.error('Ошибка:', error);
                showNotification('Не удалось сохранить продукт');
            }
        });
    }

    if (deleteButton) {
        deleteButton.addEventListener("click", async function () {
            const productId = editProductModal.dataset.productId;
            if (!productId) {
                alert("Продукт не найден для удаления");
                return;
            }

            try {
                const response = await fetch('/mixlink/products/delete', {
                    method: 'DELETE',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({ product_id: productId }),
                });
                if (!response.ok) {
                    throw new Error('Ошибка при удалении продукта');
                }
                const data = await response.json();
                products = data.products || [];
                updateProductList();
                showNotification("Товар удалён!");
                editProductModal.style.display = "none";
                resetEditForm();
                currentEditIndex = null;
            } catch (error) {
                console.error('Ошибка:', error);
                showNotification('Не удалось удалить продукт');
            }
        });
    }
    // Обновление списка товаров при загрузке страницы
    updateProductList();
});
