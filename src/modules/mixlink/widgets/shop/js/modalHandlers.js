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
    if (quantityElem) quantityElem.textContent = currentQuantity;
    
    let currentIndex = 0;
    const images = product.images || [];
    const totalImages = images.length || 1;
    const carouselImages = document.getElementById("carousel-images");

    function updateCarousel() {
        const offset = -currentIndex * 100;
        if (carouselImages) carouselImages.style.transform = `translateX(${offset}%)`;
    }

    if (carouselImages) {
        carouselImages.innerHTML = "";
        if (images.length === 0) {
            const img = document.createElement('img');
            img.src = '/mixlink/widgets/images/defult_product.svg';
            img.alt = product.name || "Товар";
            img.style.maxWidth = '200px';
            carouselImages.appendChild(img);
        } else {
            images.forEach((image, index) => {
                const img = document.createElement('img');
                img.src = image.url;
                img.alt = product.name || "Товар";
                img.style.maxWidth = '200px';
                img.dataset.index = index;
                enablePinchZoom(img);
                carouselImages.appendChild(img);
            });
        }
    }

    const prevBtn = document.getElementById("carousel-prev");
    prevBtn.addEventListener('click', () => {
        if (currentIndex > 0) {
            currentIndex--;
            updateCarousel();
        }
    });
    const nextBtn = document.getElementById("carousel-next");
    nextBtn.addEventListener('click', () => {
        if (currentIndex < totalImages - 1) {
            currentIndex++;
            updateCarousel();
        }
    });
    updateCarousel();

    document.getElementById("modal-product-title").textContent = product.name || "Название не указано";
    document.getElementById("modal-product-description").textContent = product.description || "Нет описания";
    priceElem.textContent = parseFloat(product.price).toLocaleString() + "₸";
    priceElem.setAttribute("data-price", product.price);
    if (productModal) productModal.style.display = "block";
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
}

// Функция для открытия модального окна редактирования товара
function openEditModal(product, index) {
    if (cropper) {cropper.destroy(); cropper = null;}
    isCropping = false;
    mainImageBlob = null;
    originalImageURL = null;
    cropImageBtn.textContent = "Настроить";
    cropImageBtn.style.display = "none";

    // Сброс превью
    allFiles = [];
    imagesPreview.innerHTML = ""; 

    if (product.images && product.images.length > 0) {
        product.images.forEach((image, i) => {
            // Первый URL — главный превью
            if (i === 0) {
                previewImg.src = image.url;
                previewImg.style.display = 'block';
                cropImageBtn.style.display = 'inline-block';
                addMoreBtn.style.display = 'inline-block';
            }

            // Отрисовываем миниатюру
            const thumb = document.createElement('img');
            thumb.src = image.url;
            thumb.alt = product.name;
            thumb.style.maxWidth = '100px';
            thumb.dataset.index = i;

            // Обработчик клика
            thumb.addEventListener("click", () => {
                previewImg.src = image.url;
                imagesPreview.querySelectorAll("img").forEach(i => i.classList.remove("active-thumb"));
                thumb.classList.add("active-thumb");

                // // переставить allFiles, если нужно — см. логику выше
                // const fileObj = newFiles[idx];
                // allFiles.splice(allFiles.indexOf(fileObj), 1);
                // allFiles.unshift(fileObj);
            });

            imagesPreview.appendChild(thumb);
            allFiles.push(image.url);

            // 4) клик по миниатюре — делаем её главной
            thumb.addEventListener('click', () => {
                // переставляем allFiles
                const url = allFiles[i];
                allFiles.splice(i, 1);
                allFiles.unshift(url);
                // обновляем preview
                previewImg.src = url;
                // подсветка
                imagesPreview.querySelectorAll('img')
                    .forEach(img => img.classList.remove('active-thumb'));
                thumb.classList.add('active-thumb');
            });
        });
    } else {
        previewImg.src = "/mixlink/widgets/images/defult_product.svg";
        previewImg.style.display = "block";
        cropImageBtn.style.display = "none";
        addMoreBtn.style.display = "none";
    }

    productNameInput.value = product.name || "";
    productPriceInput.value = isNaN(Number(product.price)) ? "" : product.price;
    productQuantityInput.value = product.quantity || 1;
    productDescInput.value = product.description || "";

    currentEditIndex = index;
    editProductModal.dataset.productId = product.id;
    editProductModal.style.display = "block";
    deleteBtn.style.display = product.id ? "block" : "none";
}

// Инициализация обработчиков при старте страницы
function initModalHandlers() {
    // Открыть магазины при клике на виджет
    shopWidget?.addEventListener('click', openShopModal);
    closeShopButton?.addEventListener('click', closeShopModal);
    shopModal?.addEventListener('click', e => { if (e.target === shopModal) closeShopModal(); });
    
    // Обработчики внутри «товарного» модала
    initProductModalHandlers();
}