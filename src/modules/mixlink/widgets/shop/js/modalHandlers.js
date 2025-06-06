const productModal = document.getElementById("product-modal");
const quantityElem = document.getElementById("quantity");
const decreaseBtn = document.getElementById("decrease");
const increaseBtn = document.getElementById("increase");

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
    
    document.getElementById("modal-product-image").src = product.image || "";
    document.getElementById("modal-product-title").textContent = product.name || "Название не указано";
    document.getElementById("modal-product-description").textContent = product.description || "Нет описания";
    
    const priceElem = document.getElementById("modal-product-price");
    priceElem.textContent = parseFloat(product.price).toLocaleString() + "₸";
    priceElem.setAttribute("data-price", product.price);
    
    productModal.style.display = "block";
}

// Функция для открытия модального окна редактирования товара
function openEditModal(product, index) {
    productNameInput.value = product.name || "";
    productPriceInput.value = isNaN(Number(product.price)) ? "" : product.price;
    productDescInput.value = product.description || "";
    previewImg.src = product.image || "";
    document.getElementById("product-quantity").value = product.quantity || 1;

    currentEditIndex = index;
    editProductModal.style.display = "block";
    editProductModal.dataset.productId = product.id;

    const deleteBtn = editProductModal.querySelector("#delete-button");
    deleteBtn.style.display = product.id ? "block" : "none";
}