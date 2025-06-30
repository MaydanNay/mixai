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

// Функция для открытия модального окна товара
function openProductModal(product) {
    currentProduct = product;
    currentQuantity = 1;
    
    if (quantityElem) {
        quantityElem.textContent = currentQuantity;
    }
    
    const imageGallery = document.getElementById("image-gallery");
    imageGallery.innerHTML = ""; // Очищаем галерею
    product.images.forEach(image => {
        const img = document.createElement("img");
        img.src = image.url;
        img.alt = product.name;
        img.style.maxWidth = "200px"; // Средний размер по умолчанию
        imageGallery.appendChild(img);
    });

    // document.getElementById("modal-product-image").src = product.image || "";
    document.getElementById("modal-product-title").textContent = product.name || "Название не указано";
    document.getElementById("modal-product-description").textContent = product.description || "Нет описания";
    
    priceElem.textContent = parseFloat(product.price).toLocaleString() + "₸";
    priceElem.setAttribute("data-price", product.price);
    
    productModal.style.display = "block";

    // Обработчики для кнопок размера
    document.getElementById("size-small").addEventListener("click", () => {
        imageGallery.querySelectorAll("img").forEach(img => img.style.maxWidth = "100px");
    });
    document.getElementById("size-medium").addEventListener("click", () => {
        imageGallery.querySelectorAll("img").forEach(img => img.style.maxWidth = "200px");
    });
    document.getElementById("size-large").addEventListener("click", () => {
        imageGallery.querySelectorAll("img").forEach(img => img.style.maxWidth = "300px");
    });
}

// Функция для открытия модального окна редактирования товара
function openEditModal(product, index) {
    productNameInput.value = product.name || "";
    productPriceInput.value = isNaN(Number(product.price)) ? "" : product.price;
    productDescInput.value = product.description || "";
    document.getElementById("product-quantity").value = product.quantity || 1;

    const imagesPreview = document.getElementById("images-preview");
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