// Функция для открытия модального окна магазина
function openShopModal() {
    if (shopModal) {
        shopModal.classList.add("visible");
        document.body.classList.add("modal-open");
        document.body.style.overflow = "hidden";
    }
}


// Функция для закрытия модального окна магазина
function closeShopModal() {
    if (shopModal) {
        shopModal.classList.remove("visible");
        setTimeout(() => {
            if (!shopModal.classList.contains("visible")) {
                document.body.classList.remove("modal-open");
                document.body.style.overflow = "auto";
            }
        }, 100);
    }
}

// Зум картинок в продуктовой галерее
function enablePinchZoom(img) {
    let startDist = 0;
    let startScale = 1;
    img.style.transformOrigin = 'center center';
    img.style.transition = 'transform 0.1s';

    img.addEventListener('touchstart', e => {
        if (e.touches.length === 2) {
            e.preventDefault();
            const [a, b] = e.touches;
            startDist = Math.hypot(b.pageX - a.pageX, b.pageY - a.pageY);
            const m = getComputedStyle(img).transform.match(/matrix\(([^,]+)/);
            startScale = m ? parseFloat(m[1]) : 1;
        }
    }, { passive: false });

    img.addEventListener('touchmove', e => {
        if (e.touches.length === 2) {
            e.preventDefault();
            const [a, b] = e.touches;
            const curDist = Math.hypot(b.pageX - a.pageX, b.pageY - a.pageY);
            const scale = startScale * (curDist / startDist);
            img.style.transform = `scale(${scale})`;
        }
    }, { passive: false });
}


// Функция для открытия модального окна товара
function openProductModal(product) {
    currentProduct = product;
    currentQuantity = 1;
    quantityElem.textContent = currentQuantity;

    let currentIndex = 0;
    const imgs = product.images || [];
    const mainPreview = document.getElementById("main-preview");
    const previewContainer = document.getElementById("images-preview");

    // 1) Сразу подставить главное превью первым изображением
    if (mainPreview) {
        mainPreview.src = imgs.length ? imgs[0].url : "/mixlink/widgets/images/defult_product.svg";
    }

    // Очищаем контейнер миниатюр
    previewContainer.innerHTML = "";

    // Генерируем миниатюры
    imgs.forEach((im, i) => {
        const thumb = document.createElement("img");
        thumb.src = im.url;
        thumb.dataset.index = i;
        thumb.classList.toggle("active-thumb", i === 0);
        thumb.style.cursor = "pointer";
        thumb.style.width = "60px";
        thumb.style.height = "60px";
        thumb.style.objectFit = "contain";

        thumb.addEventListener("click", () => {
            // При клике показываем выбранное изображение
            mainPreview.src = im.url;
            previewContainer.querySelectorAll("img").forEach(t => t.classList.remove("active-thumb"));
            thumb.classList.add("active-thumb");
        });

        previewContainer.appendChild(thumb);
    });

    // Заполняем текстовые данные модалки
    document.getElementById("modal-product-title").textContent = product.name;
    document.getElementById("modal-product-description").textContent = product.description;
    priceElem.textContent = `${Number(product.price).toLocaleString()} ₸`;
    priceElem.dataset.price = product.price;

    // Показываем модалку
    productModal.style.display = "block";
}


// Обработчики изменения количества и добавления в корзину
function initProductModalHandlers() {
    if (closeProductModalButton) {
        closeProductModalButton.addEventListener("click", () => {
            productModal.style.display = "none";
        });
    }

    decreaseBtn.addEventListener('click', () => {
        if (currentQuantity > 1) {
            currentQuantity--;
            quantityElem.textContent = currentQuantity;
            updateModalPrice();
        }
    });
    increaseBtn.addEventListener('click', () => {
        currentQuantity++;
        quantityElem.textContent = currentQuantity;
        updateModalPrice();
    });
    addToCartBtn.addEventListener('click', () => {
        if (!currentProduct) return;

        const existing = cart.find(item => item.id === currentProduct.id);
        if (existing) existing.quantity += currentQuantity;
        else cart.push({ ...currentProduct, quantity: currentQuantity });
        localStorage.setItem('cart', JSON.stringify(cart));
        showNotification(`Товар "${currentProduct.name}" добавлен в корзину!`);
        productModal.style.display = 'none';
        updateCartUI();
    });
}


function renderThumbnails() {
    imagesPreview.innerHTML = "";
    addMoreBtn.style.display = allFiles.length ? 'inline-block' : 'none'

    allFiles.forEach(({url}, idx) => {
        const thumb = document.createElement("img");
        thumb.src = url;
        thumb.draggable = true;
        thumb.classList.toggle("active-thumb", idx === 0);
        thumb.alt = "Превью товара";
        thumb.style.width = thumb.style.height = "100px";
        thumb.style.objectFit = "cover";
        // thumb.style.objectFit = "contain";
        thumb.dataset.index = idx

        // Начало перетаскивания
        thumb.addEventListener("dragstart", e => {
            e.dataTransfer.setData("text/plain", idx);
        });

        // Позволяет сбрасывать на этот элемент
        thumb.addEventListener("dragover", e => {
            e.preventDefault();
            thumb.classList.add("drag-over");
        }); 

        thumb.addEventListener("dragleave", e => {
            e.preventDefault();
            thumb.classList.remove("drag-over");
        });

        // При «высвобождении» — меняем порядок
        thumb.addEventListener("drop", e => {
            e.preventDefault();
            thumb.classList.remove("drag-over");

            const fromIndex = +e.dataTransfer.getData("text/plain");
            const toIndex = +thumb.dataset.index;
            if (fromIndex === toIndex) return;

            // Переставляем
            const moved = allFiles.splice(fromIndex, 1)[0];
            allFiles.splice(toIndex, 0, moved);

            // Перерисуем превью и главное изображение
            renderThumbnails();
            previewImg.src = allFiles[0].url;
        });

        thumb.addEventListener("click", () => {
                previewImg.src = url;
                previewImg.style.display = "block";
                document.querySelectorAll('.images-preview-container img')
                    .forEach(img => img.classList.remove('active-thumb'));
                thumb.classList.add('active-thumb');
        });
        imagesPreview.appendChild(thumb);
    });
}

// Функция для открытия модального окна редактирования товара
function openEditModal(product, index) {
    resetEditForm();
    currentEditIndex = index;
    editProductModal.dataset.productId = product.id;

    // Если есть уже загруженные URL — передать их в allFiles
    if (product.images?.length) {
        allFiles = product.images.map(i => ({ id: i.id, url: i.url, file: null }));
        previewImg.src = allFiles[0].url;
        previewImg.style.display = "block";
        addMoreBtn.style.display = "inline-block";
        renderThumbnails();
    }
    
    productNameInput.value = product.name || "";
    productPriceInput.value = isNaN(Number(product.price)) ? "" : product.price;
    productQuantityInput.value = product.quantity || 1;
    productDescInput.value = product.description || "";

    editProductModal.style.display = "block";
    deleteButton.style.display = product.id ? "block" : "none";
}

// Инициализация обработчиков при старте страницы
function initModalHandlers() {
    shopWidget?.addEventListener('click', openShopModal);
    closeShopButton?.addEventListener('click', closeShopModal);
    shopModal?.addEventListener('click', e => { 
        if (e.target === shopModal) closeShopModal(); 
    });
}

// // В начале DOMContentLoaded
// document.addEventListener("DOMContentLoaded", () => {
//     document.querySelectorAll('.shop-item').forEach(card => {
//         card.addEventListener('click', () => {
//             const product = {
//                 id: card.dataset.id,
//                 name: card.dataset.name,
//                 price: card.dataset.price,
//                 description: card.dataset.description,
//                 images: JSON.parse(card.dataset.imagesJson)
//             };
//             openProductModal(product);
//         });
//     });
//     initProductModalHandlers();
// });