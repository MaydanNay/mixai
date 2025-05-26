document.addEventListener("DOMContentLoaded", function () {
  /* ========== ЭЛЕМЕНТЫ ========== */
  // Элементы для магазина
  const shopModal = document.getElementById("modal-shop-modal");
  const shopWidget = document.querySelector('.widget[data-type="shop"]');
  const closeShopButton = shopModal ? shopModal.querySelector('.close-modal-button') : null;
  const shopItemsContainer = document.getElementById("shop-items");
  const shopContentContainer = document.querySelector(".shop-content");
  const emptyShopMessage = document.getElementById("empty-shop-message");

  // Элементы для редактирования/добавления товара
  const editProductModal = document.getElementById("edit-product-modal");
  const closeEditModalButton = editProductModal ? editProductModal.querySelector(".close-modal") : null;
  const saveProductButton = editProductModal ? editProductModal.querySelector("#save-product") : null;
  const productNameInput = document.getElementById("product-name");
  const productPriceInput = document.getElementById("product-price");
  const productDescInput = document.getElementById("product-description");
  const productImageInput = document.getElementById("product-image");
  const previewImg = document.getElementById("preview-img");

  /* ========== ФУНКЦИИ ОТКРЫТИЯ/ЗАКРЫТИЯ ========== */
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

  /* ========== ФУНКЦИИ ДЛЯ РАБОТЫ С ТОВАРАМИ ========== */
  // Функция для сброса формы редактирования товара
  function resetEditForm() {
    productNameInput.value = "";
    productPriceInput.value = "";
    productDescInput.value = "";
    previewImg.src = "/mixlink/widgets/images/defult_product.svg";
    productImageInput.value = "";
  }

  // Функция для отображения уведомления
  function showNotification(message) {
    const notificationContainer = document.querySelector(".notification-container") || createNotificationContainer();
    const notification = document.createElement("div");
    notification.classList.add("notification");
    notification.innerHTML = `
      ${message}
      <button class="close-btn">&times;</button>
    `;
    notificationContainer.appendChild(notification);

    // Обработчик для кнопки закрытия
    notification.querySelector(".close-btn").addEventListener("click", function () {
      notification.remove();
    });
  }

// Функция для открытия модального окна редактирования товара
function openEditModal(product, index) {
  productNameInput.value = product.name || "";
  productPriceInput.value = isNaN(Number(product.price)) ? "" : product.price; // ✅ Не вставляем NaN
  productDescInput.value = product.description || "";
  previewImg.src = product.image || "";

  currentEditIndex = index;
  editProductModal.style.display = "block";
  editProductModal.dataset.productId = product.id;
}

  // Обработчик изменения изображения товара
  productImageInput.addEventListener("change", function () {
    const file = productImageInput.files[0];
    if (file) {
      const reader = new FileReader();
      reader.onload = function (event) {
        previewImg.src = event.target.result;
      };
      reader.readAsDataURL(file);
    }
  });


  function updateProductList() {
    products.sort((a, b) => Number(b.id) - Number(a.id));
    shopItemsContainer.innerHTML = "";
    shopContentContainer.innerHTML = "";

    const addBtn = document.createElement("button");
    addBtn.classList.add("add_product");
    addBtn.id = "add-new-product";
    addBtn.innerHTML = `<img src="/mixlink/widgets/images/add_product.svg" alt="Добавить товар">`;
    addBtn.addEventListener("click", function () {
        resetEditForm();
        currentEditIndex = null;
        editProductModal.style.display = "block";
        delete editProductModal.dataset.productId;
    });
    shopContentContainer.appendChild(addBtn);

    checkEmptyState();

    products.forEach((product) => {
        const price = parseFloat(product.price); // ✅ Исправлено, теперь price всегда число

        const catalogCard = createProductCard(product.id, product.name, price, product.image, product.description);
        shopItemsContainer.appendChild(catalogCard);

        const previewCard = createProductCard(product.id, product.name, price, product.image, product.description, true);
        shopContentContainer.appendChild(previewCard);
    });

    localStorage.setItem("products", JSON.stringify(products));
}


if (saveProductButton) {
  saveProductButton.addEventListener("click", function () {
      const name = productNameInput.value.trim();
      const price = parseFloat(productPriceInput.value.trim()) || 0;
      const description = productDescInput.value.trim();
      let image = previewImg.src;

      if (!name) {
          alert("Введите название товара!");
          return;
      }

      if (price <= 0) {
          alert("Введите корректную цену!");
          return;
      }

      if (currentEditIndex === null) {
          const productImageFile = productImageInput.files[0];
          if (!productImageFile) {
              alert("Добавьте изображение товара!");
              return;
          }
          const reader = new FileReader();
          reader.onload = function (event) {
              image = event.target.result;
              const newProduct = {
                  id: Date.now().toString(),
                  name,
                  price,
                  description,
                  image
              };

              products.push(newProduct);
              updateProductList();
              showNotification("Товар добавлен!");
              editProductModal.style.display = "none";
              resetEditForm();
          };
          reader.readAsDataURL(productImageFile);
      } else {
          const product = products[currentEditIndex];
          product.name = name;
          product.price = price;
          product.description = description;

          const productImageFile = productImageInput.files[0];
          if (productImageFile) {
              const reader = new FileReader();
              reader.onload = function (event) {
                  product.image = event.target.result;
                  updateProductList();
                  showNotification("Данные товара обновлены!");
                  editProductModal.style.display = "none";
                  resetEditForm();
                  currentEditIndex = null;
              };
              reader.readAsDataURL(productImageFile);
          } else {
              product.image = image; // Берём старое изображение
              updateProductList();
              showNotification("Данные товара обновлены!");
              editProductModal.style.display = "none";
              resetEditForm();
              currentEditIndex = null;
          }
      }
  });
}



  // Обработчик удаления товара
const deleteButton = editProductModal ? editProductModal.querySelector(".delete-button") : null;
if (deleteButton) {
    deleteButton.addEventListener("click", function () {
        if (currentEditIndex !== null) {
            products.splice(currentEditIndex, 1);
            
            // ✅ Сохраняем обновлённый список в localStorage
            localStorage.setItem("products", JSON.stringify(products));

            updateProductList();
            showNotification("Товар удалён!");
            editProductModal.style.display = "none";
            resetEditForm();
            currentEditIndex = null;
        }
    });
}

// Обработчик закрытия модального окна редактирования товара
if (closeEditModalButton) {
    closeEditModalButton.addEventListener("click", function () {
        editProductModal.style.display = "none";
        resetEditForm();
        currentEditIndex = null;
    });
}})
