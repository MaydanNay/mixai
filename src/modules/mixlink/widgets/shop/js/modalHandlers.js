const shopModal = document.getElementById("modal-shop-modal");
const closeShopButton = shopModal?.querySelector(".close-modal-button") ?? null;
const shopWidget = document.querySelector('.widget[data-type="shop"]');

let currentQuantity = 1;
let currentProduct = null;
let cart = JSON.parse(localStorage.getItem("cart")) || [];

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

// Функция для обновления итоговой цены в модальном окне товара
function updateModalPrice() {
    const productModal = document.getElementById("product-modal") || document.getElementById("public-product-modal");
    if (!productModal) return;

    const priceElem = productModal.querySelector("#modal-product-price");
    if (currentProduct && priceElem) {
        const price = isNaN(Number(currentProduct.price)) ? 0 : Number(currentProduct.price);
        const finalPrice = price * currentQuantity;
        priceElem.textContent = `${finalPrice.toLocaleString()} ₸`;
    }
}


// Функция для открытия модального окна товара
function openProductModal(product) {
    const productModal = document.getElementById("product-modal") || document.getElementById("public-product-modal");
    if (!productModal) return;

    currentProduct = product;
    currentQuantity = 1;

    const mainPreview = productModal.querySelector("#main-preview");
    const imagesPreview = productModal.querySelector("#images-preview");
    const titleElem = productModal.querySelector("#modal-product-title");
    const descElem = productModal.querySelector("#modal-product-description");
    const priceElem = productModal.querySelector("#modal-product-price");
    const quantityElem = document.getElementById("quantity");

    // Заполняем текстовые данные модалки
    titleElem.textContent = product.name;
    descElem.textContent = product.description;
    priceElem.textContent = `${Number(product.price).toLocaleString()} ₸`;
    priceElem.dataset.price = product.price;
    updateModalPrice();
    quantityElem.textContent = currentQuantity;

    const imgs = product.images || [];

    // 1) Сразу подставить главное превью первым изображением
    if (mainPreview) {
        mainPreview.src = imgs.length ? imgs[0].url : "/mixlink/widgets/images/defult_product.svg";
    }

    // Очищаем контейнер миниатюр
    imagesPreview.innerHTML = "";

    // Генерируем миниатюры
    imgs.forEach((img, idx) => {
        const thumb = document.createElement("img");
        thumb.src = img.url;
        thumb.dataset.index = idx;
        thumb.classList.toggle("active-thumb", idx === 0);
        // thumb.style.cursor = "pointer";
        // thumb.style.width = "60px";
        // thumb.style.height = "60px";
        // thumb.style.objectFit = "contain";

        // При клике показываем выбранное изображение
        thumb.addEventListener("click", () => {
            mainPreview.src = img.url;
            imagesPreview.querySelectorAll("img").forEach(t => t.classList.remove("active-thumb"));
            thumb.classList.add("active-thumb");
        });
        imagesPreview.appendChild(thumb);
    });

    // Показываем модалку
    productModal.style.display = "block";
}

// Обработчики изменения количества и добавления в корзину
function initProductModalHandlers() {
    const productModal = document.getElementById("product-modal") || document.getElementById("public-product-modal");
    if (!productModal) return;

    const closeProductModalButton = document.getElementById("close-modal");
    const decreaseBtn = document.getElementById("decrease");
    const increaseBtn = document.getElementById("increase");
    const quantityElem = document.getElementById("quantity");
    const addToCartBtn = productModal?.querySelector(".add-to-cart");

    closeProductModalButton.addEventListener("click", () => {
        productModal.style.display = "none";
    });

    // Уменьшение количества
    decreaseBtn.addEventListener('click', () => {
        if (currentQuantity > 1) {
            currentQuantity--;
            quantityElem.textContent = currentQuantity;
            updateModalPrice();
        }
    });

    // Увеличение количества
    increaseBtn.addEventListener('click', () => {
        currentQuantity++;
        quantityElem.textContent = currentQuantity;
        updateModalPrice();
    });

    // Добавление товара в корзину
    addToCartBtn.addEventListener('click', () => {
        if (!currentProduct) return;

        const existing = cart.find(item => item.id === currentProduct.id);
        if (existing) existing.quantity += currentQuantity;
        else cart.push({ ...currentProduct, quantity: currentQuantity });

        // Сохраняем корзину в localStorage
        localStorage.setItem('cart', JSON.stringify(cart));
        showNotification(`Товар "${currentProduct.name}" добавлен в корзину!`);
        productModal.style.display = 'none';
        updateCartUI();
    });
}



function moveAt(pageX, pageY) {
  dragEl.style.left = `${pageX - offsetX}px`;
  dragEl.style.top  = `${pageY - offsetY}px`;
}

function onPointerDown(e) {
    original = e.currentTarget;
    dragEl = original.cloneNode(true);

    // Рассчитываем смещение относительно курсора
    const rect = original.getBoundingClientRect();
    offsetX = e.clientX - rect.left;
    offsetY = e.clientY - rect.top;

    // Подготовка элемента для перетаскивания
    dragEl.style.position = 'absolute';
    dragEl.style.zIndex = 1000;
    dragEl.style.pointerEvents = 'none';
    document.body.appendChild(dragEl);
    moveAt(e.pageX, e.pageY);

    // Слушатели для перетаскивания
    document.addEventListener('pointermove', onPointerMove);
    document.addEventListener('pointerup', onPointerUp, { once: true });

    e.preventDefault();
}

function onPointerMove(e) {
    moveAt(e.pageX, e.pageY);
    e.preventDefault();
}

function onPointerUp(e) {
    document.removeEventListener('pointermove', onPointerMove);

    // Находим элемент под пальцем:
    const drop = document.elementFromPoint(e.clientX, e.clientY);
    if (drop && drop.tagName === 'IMG' && drop.parentNode === shopEditorPreviewImgs) {
        const from = Number(original.dataset.index);
        const to = Number(drop.dataset.index);
        if (from !== to) {
            const moved = allFiles.splice(from, 1)[0];
            allFiles.splice(to, 0, moved);
            renderThumbnails();
        }
    }
    dragEl.remove();
    dragEl = null;
    original = null;
    e.preventDefault();
}


function renderThumbnails() {
    shopEditorPreviewImgs.innerHTML = "";
    shopEditorAddMoreBtn.style.display = allFiles.length ? 'inline-block' : 'none'

    allFiles.forEach(({url}, idx) => {
        const thumb = document.createElement("img");
        thumb.src = url;
        thumb.dataset.index = idx
        thumb.classList.toggle("active-thumb", idx === 0);
        thumb.style.width = thumb.style.height = "100px";
        thumb.style.objectFit = "cover";
        thumb.draggable = false;

        // Клик для смены активного изображения
        thumb.addEventListener("click", () => {
            shopEditorPreviewImg.src = url;
            shopEditorPreviewImgs.querySelectorAll("img").forEach(img => img.classList.remove('active-thumb'));
            thumb.classList.add('active-thumb');
        });

        // Поддержка мыши и касания для перетаскивания изображений
        thumb.addEventListener("pointerdown", onPointerDown);

        shopEditorPreviewImgs.appendChild(thumb);
    });
}

// Функция для открытия модального окна редактирования товара
function openEditModal(product, index) {
    resetEditForm();
    currentEditIndex = index;
    shopEditorModal.dataset.productId = product.id;

    // Если есть уже загруженные URL — передать их в allFiles
    if (product.images?.length) {
        allFiles = product.images.map(i => ({ id: i.id, url: i.url, file: null }));
        shopEditorPreviewImg.src = allFiles[0].url;
        shopEditorPreviewImg.style.display = "block";
        shopEditorAddMoreBtn.style.display = "inline-block";
        renderThumbnails();
    }
    
    shopEditProductName.value = product.name || "";
    shopEditProductPrice.value = isNaN(Number(product.price)) ? "" : product.price;
    shopEditProductQuantity.value = product.quantity || 1;
    shopEditProductDesc.value = product.description || "";

    shopEditorModal.style.display = "block";
    shopEditorDeleteButton.style.display = product.id ? "block" : "none";
}

// Инициализация обработчиков при старте страницы
function initModalHandlers() {
    shopWidget?.addEventListener('click', openShopModal);
    closeShopButton?.addEventListener('click', closeShopModal);
    shopModal?.addEventListener('click', e => { 
        if (e.target === shopModal) closeShopModal(); 
    });
}