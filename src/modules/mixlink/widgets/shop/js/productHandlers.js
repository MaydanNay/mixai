// Функция для создания товаров
function createProductCard(product, isPreview = false) {
    const card = document.createElement("div");
    card.classList.add("shop-item");
    card.dataset.id = product.id;
    card.dataset.name = product.name;
    card.dataset.price = product.price;
    card.dataset.description = product.description;

    const imgs = Array.isArray(product.images) ? product.images : (product.images ? [product.images] : []);
    if (imgs.length > 1) {
        card.dataset.images = JSON.stringify(imgs);
    } else if (imgs.length === 1) {
        card.dataset.image = JSON.stringify(imgs[0]);
    }
    
    const firstUrl = imgs[0]?.url || '/mixlink/widgets/images/defult_product.svg';
    card.innerHTML = `
        <div class="product-image">
            <img src="${firstUrl}" alt="${product.name}">
        </div>
        <div class="product-info">
            <p>${product.name}</p>
            <span>${parseFloat(product.price).toLocaleString()} ₸</span>
        </div>
    `;

    card.addEventListener("click", function () {
        if (isPreview) {
            openEditModal(product, products.findIndex(p => p.id === product.id));
        } else {
            openProductModal(product);
        }
    });
    return card;
}

// Функция для обновления товаров
function updateProductList() {
    if (!shopItemsContainer || !shopContentContainer) {
        console.error("shopItemsContainer или shopContentContainer не найден!");
        return;
    }

    products.sort((a, b) => new Date(b.created_at) - new Date(a.created_at));

    shopItemsContainer.innerHTML = "";
    shopContentContainer.innerHTML = "";

    // Воссоздаем кнопку "Добавить товар"
    const addButton = document.createElement("button");
    addButton.className = "add_product";
    addButton.id = "add-new-product";
    addButton.setAttribute("aria-label", "Добавить новый товар");
    addButton.innerHTML = '<img src="/mixlink/widgets/images/add_product.svg" alt="Добавить товар">';
    shopContentContainer.appendChild(addButton);

    // Переопределяем addBtn и добавляем обработчик
    const newAddBtn = document.getElementById("add-new-product");
    newAddBtn.addEventListener("click", () => {
        resetEditForm();
        currentEditIndex = null;
        editProductModal.style.display = "block";
    });

    checkEmptyState();

    products.forEach((product) => {
        shopItemsContainer.appendChild(createProductCard(product));
        shopContentContainer.appendChild(createProductCard(product, true));
    });
}

// Функция для получения товаров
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
    updateProductList();
}

// Функция для сохрания товаров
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

        productImageInput.value = "";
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

document.addEventListener("DOMContentLoaded", function () {
    // Обработчик загрузки и накопления изображений
    productImageInput.addEventListener("change", function () {
        const newFiles = Array.from(this.files);
        this.value = "";
        allFiles = allFiles.concat(newFiles);

        // Рендерим все превью
        imagesPreview.innerHTML = "";
        allFiles.forEach(file => {
            const reader = new FileReader();
            reader.onload = e => {
                const img = document.createElement("img");
                img.src = e.target.result;
                img.alt = "Превью товара";
                img.style.maxWidth = "100px";
                imagesPreview.appendChild(img);
            };
            reader.readAsDataURL(file);
        });

        // Главный превью из первого файла
        if (allFiles.length) {
            const readerMain = new FileReader();
            readerMain.onload = e => {
                previewImg.src = e.target.result;
                previewImg.style.display = "block";
                cropImageBtn.style.display = "inline-block";
                addMoreBtn.style.display = "inline-block";
            };    
            readerMain.readAsDataURL(allFiles[0]);
        }    

        // Сбрасываем кроппер
        if (cropper) {
            cropper.destroy();
            cropper = null;
        }
        isCropping = false;
        mainImageBlob = null;
        cropImageBtn.textContent = "Настроить";
    });

        // // Отображаем остальные изображения в images-preview
        // for (let i = 1; i < files.length; i++) {
        //     const imgReader = new FileReader();
        //     imgReader.onload = ev => {
        //         const img = document.createElement("img");
        //         img.src = ev.target.result;
        //         img.alt = "Превью товара";
        //         img.style.maxWidth = "100px"; // Ограничиваем размер превью
        //         imagesPreview.appendChild(img);
        //     };
        //     imgReader.readAsDataURL(files[i]);
        // }

    // Обработчик кнопки "Настроить"
    cropImageBtn.addEventListener("click", function () {
        if (!isCropping) {
            // previewImg.src = originalImageURL;
            previewLabel.removeAttribute("for");
            addMoreBtn.disabled = true;

            cropper = new Cropper(previewImg, {
                aspectRatio: 1,
                viewMode: 2,            // рамка не выйдет за границы
                dragMode: 'none',       // нельзя создавать новую рамку
                movable: false,         // само изображение не двигается
                scalable: false,        // нельзя масштабировать изображение
                zoomable: false,        // зум отключён
                rotatable: false,
                cropBoxMovable: true,   // рамку можно двигать
                cropBoxResizable: true, // размер рамки фиксирован
                toggleDragModeOnDblclick: false,
                ready() {
                    this.setCropBoxData({ width: 380, height: 300 }); 
                }
            });
            cropImageBtn.textContent = "Сохранить";
            isCropping = true;
        } else {
            // Сохраняем обрезанное изображение
            cropper.getCroppedCanvas().toBlob(blob => {
                mainImageBlob = blob;
                cropper.destroy();
                cropper = null;

                // Включаем обратно клик по превью
                previewLabel.setAttribute("for", "product-image-input");
                addMoreBtn.disabled = false;

                cropImageBtn.textContent = "Настроить";
                isCropping = false;
            }, 'image/png');
        }
    });

    // Обработчик сохранения товара
    saveProductButton.addEventListener("click", () => {
        const formData = new FormData();
        formData.append('product_name', productNameInput.value.trim());
        formData.append('product_price', parseFloat(productPriceInput.value.trim()) || 0);
        formData.append('product_quantity', parseInt(productQuantityInput.value.trim(), 10) || 1);
        formData.append('product_description', productDescInput.value.trim());
        if (productIdInput.value) formData.append('product_id', productIdInput.value);
        
        // Добавляем главное изображение
        if (mainImageBlob) {
            formData.append("product_images", mainImageBlob, "main_image.png");
        }

        // Потом все накопленные файлы
        allFiles.forEach(file => {
            formData.append("product_images", file);
        });

        // // Добавляем дополнительные изображения
        // for (let i = 1; i < productImageInput.files.length; i++) {
        //     formData.append("product_images", productImageInput.files[i]);
        // }
        saveProduct(formData);
    });

    // Кнопка "Загрузить еще изображение"
    addMoreBtn.addEventListener("click", () => {
        productImageInput.click();
    });
});