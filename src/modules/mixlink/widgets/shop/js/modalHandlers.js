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
            if (!document.querySelector(".modal-shop-wrapper.visible")) {
                document.body.classList.remove("modal-open");
                document.body.style.overflow = "auto";
            }
        }, 100);
    }
}

function enablePinchZoom(img) {
    let startDist = 0, startScale = 1;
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
    if (quantityElem) {
        quantityElem.textContent = currentQuantity;
    }
    
    const imageGallery = document.getElementById("image-gallery");
    imageGallery.innerHTML = "";
    (product.images || []).forEach(image => {
        const img = document.createElement('img');
        img.src = image.url;
        img.alt = product.name;
        img.style.maxWidth = '200px';
        enablePinchZoom(img);
        imageGallery.appendChild(img);
    });
    
    // if (product.images && product.images.length > 0) {
    //     product.images.forEach(image => {
    //         const img = document.createElement("img");
    //         img.src = image.url;
    //         img.alt = product.name;
    //         img.style.maxWidth = "200px";
    //         enablePinchZoom(img);
    //         imageGallery.appendChild(img);
    //     });
    // }
    document.getElementById("modal-product-title").textContent = product.name || "Название не указано";
    document.getElementById("modal-product-description").textContent = product.description || "Нет описания";
    priceElem.textContent = parseFloat(product.price).toLocaleString() + "₸";
    priceElem.setAttribute("data-price", product.price);
    productModal.style.display = "block";
}

// Обработчики изменения количества и добавления в корзину
function initProductModalHandlers() {
    closeProductModalButton.addEventListener('click', () => productModal.style.display = 'none');
    window.addEventListener('click', e => { if (e.target === productModal) productModal.style.display = 'none'; });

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

    // Размеры картинок
    sizeSmallBtn.addEventListener('click', () => document.querySelectorAll('#image-gallery img').forEach(img => img.style.maxWidth = '100px'));
    sizeMediumBtn.addEventListener('click', () => document.querySelectorAll('#image-gallery img').forEach(img => img.style.maxWidth = '200px'));
    sizeLargeBtn.addEventListener('click', () => document.querySelectorAll('#image-gallery img').forEach(img => img.style.maxWidth = '300px'));
}

// Функция для открытия модального окна редактирования товара
function openEditModal(product, index) {
    productNameInput.value = product.name || "";
    productPriceInput.value = isNaN(Number(product.price)) ? "" : product.price;
    productDescInput.value = product.description || "";
    productQuantityInput.value = product.quantity || 1;

    imagesPreview.innerHTML = "";
    if (product.images && product.images.length > 0) {
        product.images.forEach(image => {
            const img = document.createElement("img");
            img.src = image.url;
            img.alt = "Превью товара";
            img.style.maxWidth = "100px";
            imagesPreview.appendChild(img);
        });
    }

    currentEditIndex = index;
    editProductModal.style.display = "block";
    editProductModal.dataset.productId = product.id;
    deleteBtn.style.display = product.id ? "block" : "none";
}

// Инициализация обработчиков при старте страницы
function initModalHandlers() {
    shopWidget?.addEventListener('click', openShopModal);
    closeShopButton?.addEventListener('click', closeShopModal);
    shopModal?.addEventListener('click', e => { if (e.target === shopModal) closeShopModal(); });
    initProductModalHandlers();
}