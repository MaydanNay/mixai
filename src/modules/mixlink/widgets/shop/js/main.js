document.addEventListener("DOMContentLoaded", function () {
    let cart = [];
    let products = [];
    async function fetchProducts(retries = 3) {
        for (let i = 0; i < retries; i++) {
            try {
                const response = await fetch('/mixlink/products', {
                    method: 'GET',
                    headers: {'Content-Type': 'application/json'},
                });
                if (!response.ok) {
                    if (response.status === 401) {
                        window.location.href = "/business/login";
                        showNotification('Пожалуйста, войдите в систему');
                    } else {
                        showNotification('Ошибка загрузки');
                    }
                    return;
                }
                const data = await response.json();
                console.log("Response status:", response.status);
                console.log("Received data:", data);
                
                products = data.products || [];
                updateProductList();
                return;
            } catch (error) {
                if (i === retries - 1) {
                    console.error('Ошибка:', error);
                    showNotification('Не удалось загрузить товары');
                }
                await new Promise(resolve => setTimeout(resolve, 1000));
            }
        }
    }
    
    // Вызываем загрузку продуктов при старте
    fetchProducts();
    console.log(shopWidget); // Проверка доступности
});

document.addEventListener("DOMContentLoaded", function () {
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
    if (addToCartBtn) {
        addToCartBtn.addEventListener("click", function () {
            if (currentProduct) {
                const existingProduct = cart.find(item => item.name === currentProduct.name);
                if (existingProduct) {
                    existingProduct.quantity += currentQuantity;
                } else {
                    cart.push({ ...currentProduct, quantity: currentQuantity });
                }
                localStorage.setItem("cart", JSON.stringify(cart));
                showNotification(`Товар "${currentProduct.name}" добавлен в корзину!`);
                productModal.style.display = "none";
                updateCartUI();
            }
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

    if (saveProductButton) {
        saveProductButton.addEventListener("click", async function () {
            const name = productNameInput.value.trim();
            const price = parseFloat(productPriceInput.value.trim()) || 0;
            const quantity = parseInt(productQuantityInput.value.trim(), 10) || 1;
            const description = productDescInput.value.trim();
            const productId = editProductModal.dataset.productId || null;

            if (!name) {
                showNotification("Введите название товара / услуги");
                return;
            }
            if (price <= 0) {
                showNotification("Укажите стоимость товара / услуги");
                return;
            }
            if (quantity <= 0) { 
                showNotification("Количество должно быть не меньше 1"); 
                return; 
            }
            if (!productImageInput.files.length && !productId) {
                showNotification("Загрузите хотя бы одно изображение");
                return;
            }
            const formData = new FormData();
            formData.append('product_name', name);
            formData.append('product_price', price);
            formData.append('product_quantity', quantity);
            formData.append('product_description', description);
            if (productId) formData.append('product_id', productId);
            const productImageFiles = productImageInput.files;
            for (let file of productImageFiles) {
                formData.append('product_images', file);
            }

            try {
                const response = await fetch('/mixlink/products/save', {
                    method: 'POST',
                    body: formData,
                    credentials: 'include'
                });
                if (!response.ok) {
                    if (response.status === 401) {
                        window.location.href = "/business/login";
                        showNotification('Пожалуйста, войдите в систему');
                    } else if (response.status === 400) {
                        showNotification('Неверные данные. Проверьте поля');
                    } else {
                        showNotification('Ошибка сервера. Попробуйте позже');
                    }
                    return;
                }
                const data = await response.json();
                products = data.products || [];
                updateProductList();
                showNotification(productId ? "Товар обновлен!" : "Товар добавлен!");
                editProductModal.style.display = "none";
                resetEditForm();
                currentEditIndex = null;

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
                showNotification("Продукт не найден для удаления");
                return;
            }

            try {
                const response = await fetch('/mixlink/products/delete', {
                    method: 'DELETE',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({ product_id: productId }),
                });
                if (!response.ok) {
                    showNotification(`Ошибка ${response.status} при удалении`);
                    return;
                }
                if (response.status === 401) {
                    window.location.href = "/business/login";
                    showNotification('Пожалуйста, войдите в систему');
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
    updateProductList();
});
