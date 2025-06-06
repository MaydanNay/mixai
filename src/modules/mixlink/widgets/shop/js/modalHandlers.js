// // Функция для открытия модального окна магазина
// function openShopModal() {
//     if (shopModal) {
//         shopModal.classList.add("visible");
//         document.body.classList.add("modal-open");
//         document.body.style.overflow = "hidden";
//     }
// }

// // Функция для закрытия модального окна магазина
// function closeShopModal() {
//     if (shopModal) {
//         shopModal.classList.remove("visible");
//         setTimeout(() => {
//             if (!document.querySelector(".modal-shop-wrapper.visible")) {
//                 document.body.classList.remove("modal-open");
//                 document.body.style.overflow = "auto";
//             }
//         }, 100);
//     }
// }

// // Функция для открытия модального окна товара
// function openProductModal(product) {
//     currentProduct = product;
//     currentQuantity = 1;
    
//     if (quantityElem) {
//         quantityElem.textContent = currentQuantity;
//     }
    
//     document.getElementById("modal-product-image").src = product.image || "";
//     document.getElementById("modal-product-title").textContent = product.name || "Название не указано";
//     document.getElementById("modal-product-description").textContent = product.description || "Нет описания";
    
//     const priceElem = document.getElementById("modal-product-price");
//     priceElem.textContent = parseFloat(product.price).toLocaleString() + "₸";
//     priceElem.setAttribute("data-price", product.price);
    
//     productModal.style.display = "block";
// }

// // Функция для открытия модального окна редактирования товара
// function openEditModal(product, index) {
//     productNameInput.value = product.name || "";
//     productPriceInput.value = isNaN(Number(product.price)) ? "" : product.price;
//     productDescInput.value = product.description || "";
//     previewImg.src = product.image || "";

//     currentEditIndex = index;
//     editProductModal.style.display = "block";
//     editProductModal.dataset.productId = product.id;
// }



// Открыть модалку магазина
function openShopModal() {
  if (shopModal) {
    shopModal.classList.add("visible");
    document.body.classList.add("modal-open");
    document.body.style.overflow = "hidden";
  }
}

// Закрыть модалку магазина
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

// Открыть модалку просмотра товара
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
  priceElem.textContent = parseFloat(product.price).toLocaleString() + " ₸";
  priceElem.setAttribute("data-price", product.price);

  productModal.style.display = "block";
}

// Открыть модалку редактирования товара
// Если product == null → «Добавить новый», иначе — «Редактировать»
function openEditModal(product) {
  if (product) {
    // Заполняем поля из существующего объекта
    productIdInput.value       = product.id;
    productNameInput.value     = product.name || "";
    productPriceInput.value    = isNaN(Number(product.price)) ? "" : product.price;
    productQuantityInput.value = product.quantity || "";
    productDescInput.value     = product.description || "";
    previewImg.src             = product.image || "/mixlink/widgets/images/defult_product.svg";
    deleteButton.style.display = "inline-block";
  } else {
    // Новый товар
    productIdInput.value = "";
    resetEditForm();  // Очистить все поля
    previewImg.src = "/mixlink/widgets/images/defult_product.svg";
    deleteButton.style.display = "none";
  }
  editProductModal.style.display = "block";
}
