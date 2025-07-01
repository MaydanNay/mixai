document.addEventListener("DOMContentLoaded", function () {
    initModalHandlers();
    let cropper;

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
    fetchProducts();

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
            if (editProductModal) editProductModal.style.display = "none";
            resetEditForm();
            if (cropper) {
                cropper.destroy();
                cropper = null;
            }
            currentEditIndex = null;
        });
    }

    // if (productImageInput) {
    //     productImageInput.addEventListener("change", function () {
    //         const file = this.files[0];
    //         if (file) {
    //             const reader = new FileReader();
    //             reader.onload = function (e) {
    //                 cropperContainer.style.display = "block";
    //                 cropperImage.src = e.target.result;
    //                 if (cropper) cropper.destroy();
    //                 cropper = new Cropper(cropperImage, {
    //                     aspectRatio: 1,
    //                     viewMode: 1,
    //                     movable: true,
    //                     scalable: true,
    //                     zoomable: true,
    //                     rotatable: false,
    //                 });
    //             };
    //             reader.readAsDataURL(file);
    //         }
    //     });
    // }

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
            
            if (cropper) {
                const canvas = cropper.getCroppedCanvas();
                canvas.toBlob(blob => {
                    formData.append("product_images", blob, "cropped_image.png");
                    Array.from(productImageInput.files).forEach(file => {
                        formData.append("product_images", file);
                    });
                    saveProduct(formData);
                }, 'image/png');
            } else if (productImageInput.files.length) {
                Array.from(productImageInput.files).forEach(file => {
                    formData.append("product_images", file);
                });
                saveProduct(formData);
            } else {
                saveProduct(formData);
            }
            showNotification(productId ? "Товар обновлен!" : "Товар добавлен!");
        });
    }

    async function saveProduct(formData) {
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
            editProductModal.style.display = "none";
            resetEditForm();
            if (cropper) {
                cropper.destroy();
                cropper = null;
            }
            currentEditIndex = null;

            if (typeof changeTab === "function") {
                changeTab("shop");
            }
        } catch (error) {
            console.error('Ошибка:', error);
            showNotification('Не удалось сохранить продукт');
        }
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
                if (cropper) {
                    cropper.destroy();
                    cropper = null;
                }
                currentEditIndex = null;
            } catch (error) {
                console.error('Ошибка:', error);
                showNotification('Не удалось удалить продукт');
            }
        });
    }
});
