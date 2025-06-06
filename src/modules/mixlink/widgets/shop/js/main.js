// document.addEventListener("DOMContentLoaded", function () {
//   // Инициализация обработчиков событий для магазина
//   if (shopWidget) {
//     shopWidget.addEventListener("click", openShopModal);
//   }
//   if (closeShopButton) {
//     closeShopButton.addEventListener("click", closeShopModal);
//   }
//   if (shopModal) {
//     shopModal.addEventListener("click", (e) => {
//       if (e.target === shopModal) {
//         closeShopModal();
//       }
//     });
//   }

//   // Обработчики для модального окна товара
//   if (closeProductModalButton) {
//     closeProductModalButton.addEventListener("click", function () {
//       productModal.style.display = "none";
//     });
//   }
//   window.addEventListener("click", function (event) {
//     if (event.target === productModal) {
//       productModal.style.display = "none";
//     }
//   });
//   if (decreaseBtn) {
//     decreaseBtn.addEventListener("click", function () {
//       if (currentQuantity > 1) {
//         currentQuantity--;
//         quantityElem.textContent = currentQuantity;
//         updateModalPrice();
//       }
//     });
//   }
//   if (increaseBtn) {
//     increaseBtn.addEventListener("click", function () {
//       currentQuantity++;
//       quantityElem.textContent = currentQuantity;
//       updateModalPrice();
//     });
//   }

//   // Обработчики для редактирования товаров
//   if (closeEditModalButton) {
//     closeEditModalButton.addEventListener("click", function () {
//       editProductModal.style.display = "none";
//       resetEditForm();
//       currentEditIndex = null;
//     });
//   }
//   productImageInput.addEventListener("change", function () {
//     const file = productImageInput.files[0];
//     if (file) {
//       const reader = new FileReader();
//       reader.onload = function (event) {
//         previewImg.src = event.target.result;
//       };
//       reader.readAsDataURL(file);
//     }
//   });
//   if (saveProductButton) {
//     saveProductButton.addEventListener("click", function () {
//       const name = productNameInput.value.trim();
//       const price = parseFloat(productPriceInput.value.trim()) || 0;
//       const description = productDescInput.value.trim();
//       let image = previewImg.src;

//       if (!name) {
//         alert("Введите название товара!");
//         return;
//       }
//       if (price <= 0) {
//         alert("Введите корректную цену!");
//         return;
//       }

//       if (currentEditIndex === null) {
//         const productImageFile = productImageInput.files[0];
//         if (!productImageFile) {
//           alert("Добавьте изображение товара!");
//           return;
//         }
//         const reader = new FileReader();
//         reader.onload = function (event) {
//           image = event.target.result;
//           const newProduct = { id: Date.now().toString(), name, price, description, image };
//           products.push(newProduct);
//           updateProductList();
//           showNotification("Товар добавлен!");
//           editProductModal.style.display = "none";
//           resetEditForm();
//         };
//         reader.readAsDataURL(productImageFile);
//       } else {
//         const product = products[currentEditIndex];
//         product.name = name;
//         product.price = price;
//         product.description = description;

//         const productImageFile = productImageInput.files[0];
//         if (productImageFile) {
//           const reader = new FileReader();
//           reader.onload = function (event) {
//             product.image = event.target.result;
//             updateProductList();
//             showNotification("Данные товара обновлены!");
//             editProductModal.style.display = "none";
//             resetEditForm();
//             currentEditIndex = null;
//           };
//           reader.readAsDataURL(productImageFile);
//         } else {
//           product.image = image;
//           updateProductList();
//           showNotification("Данные товара обновлены!");
//           editProductModal.style.display = "none";
//           resetEditForm();
//           currentEditIndex = null;
//         }
//       }
//     });
//   }
//   if (deleteButton) {
//     deleteButton.addEventListener("click", function () {
//       if (currentEditIndex !== null) {
//         products.splice(currentEditIndex, 1);
//         localStorage.setItem("products", JSON.stringify(products));
//         updateProductList();
//         showNotification("Товар удалён!");
//         editProductModal.style.display = "none";
//         resetEditForm();
//         currentEditIndex = null;
//       }
//     });
//   }
//   // Обновление списка товаров при загрузке страницы
//   updateProductList();
// });






document.addEventListener("DOMContentLoaded", function () {
  // 1) Инициализация открытия/закрытия окна магазина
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

  // 2) Обработчики для окна просмотра товара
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

  // 3) Обработчики для редактирования/добавления товара
  if (closeEditModalButton) {
    closeEditModalButton.addEventListener("click", function () {
      editProductModal.style.display = "none";
      resetEditForm();
    });
  }

  // Превью изображения при выборе файла
  if (productImageInput) {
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
  }

  // Сохранение нового или обновление существующего товара
  if (saveProductButton) {
    saveProductButton.addEventListener("click", async function (e) {
      e.preventDefault();

      const name = productNameInput.value.trim();
      const price = parseFloat(productPriceInput.value.trim()) || 0;
      const quantity = parseInt(productQuantityInput.value.trim()) || 0;
      const description = productDescInput.value.trim();
      const productId = productIdInput.value; // "" если новый, иначе UUID

      if (!name) {
        alert("Введите название товара!");
        return;
      }
      if (price <= 0) {
        alert("Введите корректную цену!");
        return;
      }
      if (quantity < 0) {
        alert("Введите корректное количество!");
        return;
      }

      // Собираем FormData
      const formData = new FormData();
      if (productImageInput.files.length) {
        formData.append("product_image", productImageInput.files[0]);
      }
      formData.append("product_name", name);
      formData.append("product_price", price);
      formData.append("product_quantity", quantity);
      formData.append("product_description", description);
      // Если редактируем → укажем product_id, иначе останется пустой строкой
      formData.append("product_id", productId);

      try {
        const resp = await fetch("/mixlink/products/save", {
          method: "POST",
          body: formData,
          credentials: "include"
        });
        if (!resp.ok) {
          const err = await resp.json();
          alert("Ошибка при сохранении товара: " + (err.detail || resp.statusText));
          return;
        }
        const data = await resp.json();
        // После сохранения бекенд возвращает { products: [...] }
        products = data.products;
        updateProductList();
        showNotification(productId ? "Товар обновлён!" : "Товар добавлен!");
        editProductModal.style.display = "none";
        resetEditForm();
      } catch (err) {
        console.error("Network error:", err);
        alert("Сетевая ошибка при сохранении товара");
      }
    });
  }

  // Удаление товара
  if (deleteButton) {
    deleteButton.addEventListener("click", async function () {
      const productId = productIdInput.value;
      if (!productId) return;
      if (!confirm("Удалить этот товар?")) return;

      try {
        const resp = await fetch("/mixlink/products/delete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ product_id: productId }),
          credentials: "include"
        });
        if (!resp.ok) {
          const err = await resp.json();
          alert("Ошибка при удалении: " + (err.detail || resp.statusText));
          return;
        }
        const data = await resp.json();
        products = data.products;
        updateProductList();
        showNotification("Товар удалён!");
        editProductModal.style.display = "none";
        resetEditForm();
      } catch (err) {
        console.error("Network error:", err);
        alert("Сетевая ошибка при удалении товара");
      }
    });
  }

  // 4) При загрузке страницы ― запросить список товаров
  fetchProducts();
});

// Функция для запроса списка товаров
async function fetchProducts() {
  try {
    const resp = await fetch("/mixlink/products/", {
      method: "GET",
      credentials: "include"
    });
    if (!resp.ok) {
      console.warn("Не удалось загрузить товары:", resp.status);
      products = [];
      updateProductList();
      return;
    }
    const data = await resp.json();
    products = data.products || [];
    updateProductList();
  } catch (err) {
    console.error("Ошибка при fetchProducts:", err);
    products = [];
    updateProductList();
  }
}
