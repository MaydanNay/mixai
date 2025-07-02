// Функция для создания товаров
function createProductCard(product, isPreview = false) {
    const card = document.createElement("div");
    card.classList.add("shop-item");
    card.dataset.id = product.id;

    // Выбираем URL. Если мы в режиме редактирования этой карточки — берём allFiles[0].url
    let thumbUrl;
    if (isPreview && currentEditIndex !== null && product.id === editProductModal.dataset.productId) {
        thumbUrl = allFiles[0]?.url || '/mixlink/widgets/images/defult_product.svg';
    } else {
        thumbUrl = product.images?.[0]?.url || '/mixlink/widgets/images/defult_product.svg';
    }

    // const imgs = product.images || [];
    // const thumbUrl = imgs[0]?.url || '/mixlink/widgets/images/defult_product.svg';
    
    card.innerHTML = `
        <div class="product-image">
            <img src="${thumbUrl}" alt="${product.name}">
        </div>
        <div class="product-info">
            <p>${product.name}</p>
            <span>${parseFloat(product.price).toLocaleString()} ₸</span>
        </div>
    `;

    card.onclick = () => {
        if (isPreview) {
            openEditModal(product, products.findIndex(p => p.id === product.id));
        } else {
            openProductModal(product);
        }
    };
    return card;
}

// Функция для обновления товаров
function updateProductList() {
    if (!shopItemsContainer || !shopContentContainer) {
        console.error("shopItemsContainer или shopContentContainer не найден!");
        return;
    }

    shopItemsContainer.innerHTML = "";
    shopContentContainer.innerHTML = "";

    if (!document.getElementById("add-new-product")) {
        // Воссоздаем кнопку "Добавить товар"
        const addButton = document.createElement("button");
        addButton.className = "add_product";
        addButton.id = "add-new-product";
        addButton.setAttribute("aria-label", "Добавить новый товар");
        addButton.innerHTML = '<img src="/mixlink/widgets/images/add_product.svg" alt="Добавить товар">';
        shopContentContainer.appendChild(addButton);
    }
    // Переопределяем addBtn и добавляем обработчик
    const newAddBtn = document.getElementById("add-new-product");
    newAddBtn.onclick = () => {
        resetEditForm();
        currentEditIndex = null;
        editProductModal.style.display = "block";
    };

    checkEmptyState();

    products.sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
        .forEach((product) => {
            shopItemsContainer.appendChild(createProductCard(product, false));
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
                    console.error("Ошибка загрузки продуктов:", response.status, response.statusText);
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

// Функция для удаления товаров
async function deleteProduct(productId) {
    try {
        const response = await fetch('/mixlink/products/delete', {
            method: 'DELETE',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ product_id: productId }),
        });
        if (!response.ok) {
            if (response.status === 401) {
                window.location.href = "/business/login";
                showNotification('Пожалуйста, войдите в систему');
            } else {
                showNotification('Ошибка сервера. Попробуйте позже');
            }
            return;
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

        if (typeof changeTab === "function") {
            changeTab("shop");
        }
    } catch (error) {
        console.error('Ошибка:', error);
        showNotification('Не удалось удалить продукт');
    }
}


























// document.addEventListener("DOMContentLoaded", function () {
//     initModalHandlers();
//     fetchProducts();

//     // Обработчик загрузки и накопления изображений
//     productImageInput.onchange = () => {
//         Array.from(productImageInput.files).forEach(file => {
//             allFiles.push(URL.createObjectURL(file));
//         });
//         renderThumbnails();

//         // новый главный preview
//         previewImg.src = allFiles[0];
//         previewImg.style.display = 'block';
//         cropImageBtn.style.display = addMoreBtn.style.display = 'inline-block';
        
//         // сброс input-а и Cropper
//         productImageInput.value = "";
//         if (cropper) { cropper.destroy(); cropper = null; }
//         isCropping = false;
//         mainImageBlob = null;
//         cropImageBtn.textContent = "Настроить";
//     };

//     // Обработчик кнопки "Настроить"
//     cropImageBtn.onclick = () => {
//         if (!isCropping) {
//             // previewImg.src = originalImageURL;
//             previewLabel.removeAttribute("for");
//             addMoreBtn.disabled = true;

//             cropper = new Cropper(previewImg, {
//                 aspectRatio: 1,
//                 viewMode: 2,            // рамка не выйдет за границы
//                 dragMode: 'none',       // нельзя создавать новую рамку
//                 movable: false,         // само изображение не двигается
//                 scalable: false,        // нельзя масштабировать изображение
//                 zoomable: false,        // зум отключён
//                 rotatable: false,
//                 cropBoxMovable: true,   // рамку можно двигать
//                 cropBoxResizable: true, // размер рамки фиксирован
//                 toggleDragModeOnDblclick: false,
//                 ready() {
//                     this.setCropBoxData({ width: 380, height: 300 }); 
//                 }
//             });
//             cropImageBtn.textContent = "Сохранить";
//             isCropping = true;
//         } else {
//             // Сохраняем обрезанное изображение
//             cropper.getCroppedCanvas().toBlob(blob => {
//                 mainImageBlob = blob;
//                 cropper.destroy();
//                 cropper = null;

//                 // Включаем обратно клик по превью
//                 previewLabel.setAttribute("for", "product-image-input");
//                 addMoreBtn.disabled = false;

//                 cropImageBtn.textContent = "Настроить";
//                 isCropping = false;
//             }, 'image/png');
//         }
//     };

//     // Обработчик сохранения товара
//     saveProductButton.addEventListener("click", () => {
//         const formData = new FormData();
//         formData.append('product_name', productNameInput.value.trim());
//         formData.append('product_price', parseFloat(productPriceInput.value.trim()) || 0);
//         formData.append('product_quantity', parseInt(productQuantityInput.value.trim(), 10) || 1);
//         formData.append('product_description', productDescInput.value.trim());
//         if (productIdInput.value) formData.append('product_id', productIdInput.value);
        
//         // Добавляем главное изображение
//         if (mainImageBlob) formData.append("product_images", mainImageBlob, "main_image.png");

//         // Потом все накопленные файлы
//         productImageInput.onchange = () => {
//             Array.from(productImageInput.files).forEach(file => {
//                 allFiles.push(file);
//                 // const url = URL.createObjectURL(file);
//                 // allFiles.forEach(url => formData.append("product_images", url));
//                 allFiles.forEach((file, index) => {
//                     formData.append("product_images", file, `image_${index}.png`);
//                 }); 
//             });
//             renderThumbnails();
//         };
//         saveProduct(formData);
//     });

//     // Кнопка "Загрузить еще изображение"
//     addMoreBtn.onclick = () => productImageInput.click();
// });