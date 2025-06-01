document.addEventListener("DOMContentLoaded", function () {
  // Инициализация обработчиков событий для магазина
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

  // Обработчики для модального окна товара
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
  if (decreaseBtn) {
    decreaseBtn.addEventListener("click", function () {
      if (currentQuantity > 1) {
        currentQuantity--;
        quantityElem.textContent = currentQuantity;
        updateModalPrice();
      }
    });
  }
  if (increaseBtn) {
    increaseBtn.addEventListener("click", function () {
      currentQuantity++;
      quantityElem.textContent = currentQuantity;
      updateModalPrice();
    });
  }

  // Обработчики для редактирования товаров
  if (closeEditModalButton) {
    closeEditModalButton.addEventListener("click", function () {
      editProductModal.style.display = "none";
      resetEditForm();
      currentEditIndex = null;
    });
  }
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
          const newProduct = { id: Date.now().toString(), name, price, description, image };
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
          product.image = image;
          updateProductList();
          showNotification("Данные товара обновлены!");
          editProductModal.style.display = "none";
          resetEditForm();
          currentEditIndex = null;
        }
      }
    });
  }
  if (deleteButton) {
    deleteButton.addEventListener("click", function () {
      if (currentEditIndex !== null) {
        products.splice(currentEditIndex, 1);
        localStorage.setItem("products", JSON.stringify(products));
        updateProductList();
        showNotification("Товар удалён!");
        editProductModal.style.display = "none";
        resetEditForm();
        currentEditIndex = null;
      }
    });
  }

  // Обновление списка товаров при загрузке страницы
  updateProductList();
});