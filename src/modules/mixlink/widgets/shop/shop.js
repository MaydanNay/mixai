// document.addEventListener("DOMContentLoaded", function () {
//   /* ========== ЭЛЕМЕНТЫ ========== */
//   // Элементы для магазина
//   const shopModal = document.getElementById("modal-shop-modal");
//   const shopWidget = document.querySelector('.widget[data-type="shop"]');
//   const closeShopButton = shopModal ? shopModal.querySelector('.close-modal-button') : null;
//   const shopItemsContainer = document.getElementById("shop-items");
//   const shopContentContainer = document.querySelector(".shop-content");
//   const emptyShopMessage = document.getElementById("empty-shop-message");

//   // Элементы для редактирования/добавления товара
//   const editProductModal = document.getElementById("edit-product-modal");
//   const closeEditModalButton = editProductModal ? editProductModal.querySelector(".close-modal") : null;
//   const saveProductButton = editProductModal ? editProductModal.querySelector("#save-product") : null;
//   const productNameInput = document.getElementById("product-name");
//   const productPriceInput = document.getElementById("product-price");
//   const productDescInput = document.getElementById("product-description");
//   const productImageInput = document.getElementById("product-image");
//   const previewImg = document.getElementById("preview-img");

//   // Элементы для просмотра товара (модальное окно товара)
//   const productModal = document.getElementById("product-modal");
//   const closeProductModalButton = document.getElementById("close-modal");
//   const decreaseBtn = document.getElementById("decrease");
//   const increaseBtn = document.getElementById("increase");
//   const quantityElem = document.getElementById("quantity");
//   const addToCartBtn = productModal ? productModal.querySelector(".add-to-cart") : null;

//   let currentProduct = null;
//   let currentQuantity = 1;
//   let products = JSON.parse(localStorage.getItem("products")) || [];
//   let currentEditIndex = null;

//   /* ========== ФУНКЦИИ ОТКРЫТИЯ/ЗАКРЫТИЯ ========== */
//   // Функция для открытия модального окна магазина
//   function openShopModal() {
//     if (shopModal) {
//       shopModal.classList.add("visible");
//       document.body.classList.add("modal-open");
//       document.body.style.overflow = "hidden";
//     }
//   }

//   // Функция для закрытия модального окна магазина
//   function closeShopModal() {
//     if (shopModal) {
//       shopModal.classList.remove("visible");
//       setTimeout(() => {
//         if (!document.querySelector(".modal-shop-wrapper.visible")) {
//           document.body.classList.remove("modal-open");
//           document.body.style.overflow = "auto";
//         }
//       }, 100);
//     }
//   }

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

//   /* ========== ФУНКЦИИ ДЛЯ РАБОТЫ С ТОВАРАМИ ========== */
//   // Функция для сброса формы редактирования товара
//   function resetEditForm() {
//     productNameInput.value = "";
//     productPriceInput.value = "";
//     productDescInput.value = "";
//     previewImg.src = "/mixlink/widgets/images/defult_product.svg";
//     productImageInput.value = "";
//   }

//   // Функция для отображения уведомления
//   function showNotification(message) {
//     const notificationContainer = document.querySelector(".notification-container") || createNotificationContainer();
//     const notification = document.createElement("div");
//     notification.classList.add("notification");
//     notification.innerHTML = `
//       ${message}
//       <button class="close-btn">&times;</button>
//     `;
//     notificationContainer.appendChild(notification);

//     // Обработчик для кнопки закрытия
//     notification.querySelector(".close-btn").addEventListener("click", function () {
//       notification.remove();
//     });
//   }

//   // Функция для создания контейнера уведомлений
//   function createNotificationContainer() {
//     const container = document.createElement("div");
//     container.classList.add("notification-container");
//     document.body.appendChild(container);
//     return container;
//   }

//   // Функция для проверки состояния пустого магазина
//   function checkEmptyState() {
//     if (emptyShopMessage) {
//       emptyShopMessage.style.display = products.length === 0 ? "block" : "none";
//     }
//   }

//   function createProductCard(id, name, price, image, description, isPreview = false) {
//     const card = document.createElement("div");
//     card.classList.add("shop-item");
//     card.dataset.id = id;
//     card.dataset.name = name; // Название товара
//     card.dataset.price = price; // Цена за 1 шт. – именно то значение, которое ввёл пользователь
//     card.dataset.image = image;
//     card.dataset.description = description;
    
//     card.innerHTML = `
//       <div class="product-image">
//         <img src="${image}" alt="${name}">
//       </div>
//       <div class="product-info">
//         <p>${name}</p>
//         <span>${parseFloat(price).toLocaleString()} ₸</span>
//       </div>
//     `;

//     card.addEventListener("click", function () {
//         if (isPreview) {
//             openEditModal({ id, name, price, image, description }, products.findIndex(p => p.id === id));
//         } else {
//             openProductModal({ id, name, price, image, description });
//         }
//     });

//     return card;
// }

// // Функция для обновления итоговой цены в модальном окне товара
// function updateModalPrice() {
//   const priceElem = document.getElementById("modal-product-price");
//   if (currentProduct && priceElem) {
//       const price = isNaN(Number(currentProduct.price)) ? 0 : Number(currentProduct.price); // ✅ Улучшенная проверка
//       const finalPrice = price * currentQuantity;
//       priceElem.textContent = `${finalPrice.toLocaleString()} ₸`;
//   }
// }

// // Функция для открытия модального окна товара
// function openProductModal(product) {
//   currentProduct = product;
//   currentQuantity = 1;
  
//   if (quantityElem) {
//     quantityElem.textContent = currentQuantity;
//   }
  
//   document.getElementById("modal-product-image").src = product.image || "";
//   document.getElementById("modal-product-title").textContent = product.name || "Название не указано";
//   document.getElementById("modal-product-description").textContent = product.description || "Нет описания";
  
//   // Обновляем элемент цены: устанавливаем текст и data-price
//   const priceElem = document.getElementById("modal-product-price");
//   // Здесь product.price — это цена за 1 шт., которую задал пользователь
//   priceElem.textContent = parseFloat(product.price).toLocaleString() + "₸";
//   priceElem.setAttribute("data-price", product.price);
  
//   productModal.style.display = "block";
// }




// // Функция для открытия модального окна редактирования товара
// function openEditModal(product, index) {
//   productNameInput.value = product.name || "";
//   productPriceInput.value = isNaN(Number(product.price)) ? "" : product.price; // ✅ Не вставляем NaN
//   productDescInput.value = product.description || "";
//   previewImg.src = product.image || "";

//   currentEditIndex = index;
//   editProductModal.style.display = "block";
//   editProductModal.dataset.productId = product.id;
// }

//   // Обработчик изменения изображения товара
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


//   function updateProductList() {
//     products.sort((a, b) => Number(b.id) - Number(a.id));
//     shopItemsContainer.innerHTML = "";
//     shopContentContainer.innerHTML = "";

//     const addBtn = document.createElement("button");
//     addBtn.classList.add("add_product");
//     addBtn.id = "add-new-product";
//     addBtn.innerHTML = `<img src="/mixlink/widgets/images/add_product.svg" alt="Добавить товар">`;
//     addBtn.addEventListener("click", function () {
//         resetEditForm();
//         currentEditIndex = null;
//         editProductModal.style.display = "block";
//         delete editProductModal.dataset.productId;
//     });
//     shopContentContainer.appendChild(addBtn);

//     checkEmptyState();

//     products.forEach((product) => {
//         const price = parseFloat(product.price); // ✅ Исправлено, теперь price всегда число

//         const catalogCard = createProductCard(product.id, product.name, price, product.image, product.description);
//         shopItemsContainer.appendChild(catalogCard);

//         const previewCard = createProductCard(product.id, product.name, price, product.image, product.description, true);
//         shopContentContainer.appendChild(previewCard);
//     });

//     localStorage.setItem("products", JSON.stringify(products));
// }


// if (saveProductButton) {
//   saveProductButton.addEventListener("click", function () {
//       const name = productNameInput.value.trim();
//       const price = parseFloat(productPriceInput.value.trim()) || 0;
//       const description = productDescInput.value.trim();
//       let image = previewImg.src;

//       if (!name) {
//           alert("Введите название товара!");
//           return;
//       }

//       if (price <= 0) {
//           alert("Введите корректную цену!");
//           return;
//       }

//       if (currentEditIndex === null) {
//           const productImageFile = productImageInput.files[0];
//           if (!productImageFile) {
//               alert("Добавьте изображение товара!");
//               return;
//           }
//           const reader = new FileReader();
//           reader.onload = function (event) {
//               image = event.target.result;
//               const newProduct = {
//                   id: Date.now().toString(),
//                   name,
//                   price,
//                   description,
//                   image
//               };

//               products.push(newProduct);
//               updateProductList();
//               showNotification("Товар добавлен!");
//               editProductModal.style.display = "none";
//               resetEditForm();
//           };
//           reader.readAsDataURL(productImageFile);
//       } else {
//           const product = products[currentEditIndex];
//           product.name = name;
//           product.price = price;
//           product.description = description;

//           const productImageFile = productImageInput.files[0];
//           if (productImageFile) {
//               const reader = new FileReader();
//               reader.onload = function (event) {
//                   product.image = event.target.result;
//                   updateProductList();
//                   showNotification("Данные товара обновлены!");
//                   editProductModal.style.display = "none";
//                   resetEditForm();
//                   currentEditIndex = null;
//               };
//               reader.readAsDataURL(productImageFile);
//           } else {
//               product.image = image; // Берём старое изображение
//               updateProductList();
//               showNotification("Данные товара обновлены!");
//               editProductModal.style.display = "none";
//               resetEditForm();
//               currentEditIndex = null;
//           }
//       }
//   });
// }



//   // Обработчик удаления товара
// const deleteButton = editProductModal ? editProductModal.querySelector(".delete-button") : null;
// if (deleteButton) {
//     deleteButton.addEventListener("click", function () {
//         if (currentEditIndex !== null) {
//             products.splice(currentEditIndex, 1);
            
//             // ✅ Сохраняем обновлённый список в localStorage
//             localStorage.setItem("products", JSON.stringify(products));

//             updateProductList();
//             showNotification("Товар удалён!");
//             editProductModal.style.display = "none";
//             resetEditForm();
//             currentEditIndex = null;
//         }
//     });
// }

// // Обработчик закрытия модального окна редактирования товара
// if (closeEditModalButton) {
//     closeEditModalButton.addEventListener("click", function () {
//         editProductModal.style.display = "none";
//         resetEditForm();
//         currentEditIndex = null;
//     });
// }


//   /* ========== ФУНКЦИИ ДЛЯ МОДАЛЬНОГО ОКНА ТОВАРА ========== */
//   // Обработчик уменьшения количества товара
//   if (decreaseBtn) {
//     decreaseBtn.addEventListener("click", function () {
//       if (currentQuantity > 1) {
//         currentQuantity--;
//         quantityElem.textContent = currentQuantity;
//         updateModalPrice();
//       }
//     });
//   }

//   // Обработчик увеличения количества товара
//   if (increaseBtn) {
//     increaseBtn.addEventListener("click", function () {
//       currentQuantity++;
//       quantityElem.textContent = currentQuantity;
//       updateModalPrice();
//     });
//   }

// // Функция для отображения уведомления
// function showNotification(message) {
//   let notificationContainer = document.querySelector(".notification-container");

//   // Если контейнера нет, создаем его
//   if (!notificationContainer) {
//     notificationContainer = document.createElement("div");
//     notificationContainer.classList.add("notification-container");
//     document.body.appendChild(notificationContainer);
//   }

//   const notification = document.createElement("div");
//   notification.classList.add("notification");
//   notification.innerHTML = `
//     ${message}
//     <button class="close-btn">&times;</button>
//   `;

//   notificationContainer.appendChild(notification);

//   // Удаление при клике на кнопку закрытия
//   notification.querySelector(".close-btn").addEventListener("click", function () {
//     notification.remove();
//   });

//   // Автоудаление через 3 секунды
//   setTimeout(() => {
//     notification.remove();
//   }, 3000);
// }
//   // Функция для создания контейнера уведомлений
//   function createNotificationContainer() {
//     const container = document.createElement("div");
//     container.classList.add("notification-container");
//     document.body.appendChild(container);
//     return container;
//   }

//   // Обновление списка товаров при загрузке страницы
//   updateProductList();
// });



document.addEventListener("DOMContentLoaded", function () {
    /* ========== ЭЛЕМЕНТЫ ========== */
    const shopItemsContainer = document.getElementById("shop-items");
    const emptyShopMessage = document.getElementById("empty-shop-message");
    const addNewProductBtn = document.getElementById("add-new-product");

    // Элементы для редактирования/добавления товара
    const editProductModal = document.getElementById("edit-product-modal");
    const closeEditModalButton = editProductModal.querySelector(".close-modal");
    const saveProductButton = editProductModal.querySelector("#save-product");
    const productNameInput = document.getElementById("product-name");
    const productPriceInput = document.getElementById("product-price");
    const productDescInput = document.getElementById("product-description");
    const productImageInput = document.getElementById("product-image");
    const previewImg = document.getElementById("preview-img");

    // Элементы для просмотра товара
    const productModal = document.getElementById("product-modal");
    const closeProductModalButton = document.getElementById("close-modal");
    const decreaseBtn = document.getElementById("decrease");
    const increaseBtn = document.getElementById("increase");
    const quantityElem = document.getElementById("quantity");
    const addToCartBtn = productModal.querySelector(".add-to-cart");

    let currentProduct = null;
    let currentQuantity = 1;
    let products = JSON.parse(localStorage.getItem("products")) || [];
    let currentEditIndex = null;

    /* ========== ФУНКЦИИ ========== */
    // Сброс формы редактирования
    function resetEditForm() {
        productNameInput.value = "";
        productPriceInput.value = "";
        productDescInput.value = "";
        previewImg.src = "/mixlink/widgets/images/defult_product.svg";
        productImageInput.value = "";
    }

    // Проверка пустого состояния
    function checkEmptyState() {
        emptyShopMessage.style.display = products.length === 0 ? "block" : "none";
    }

    // Создание карточки товара
    function createProductCard(id, name, price, image, description) {
        const card = document.createElement("div");
        card.classList.add("shop-item");
        card.dataset.id = id;
        card.dataset.name = name;
        card.dataset.price = price;
        card.dataset.image = image;
        card.dataset.description = description;

        card.innerHTML = `
            <div class="product-image">
                <img src="${image}" alt="${name}">
            </div>
            <div class="product-info">
                <p>${name}</p>
                <span>${parseFloat(price).toLocaleString()} ₸</span>
            </div>
        `;

        card.addEventListener("click", function () {
            openProductModal({ id, name, price, image, description });
        });

        return card;
    }

    // Обновление списка товаров
    function updateProductList() {
        shopItemsContainer.innerHTML = "";
        checkEmptyState();

        products.forEach((product) => {
            const card = createProductCard(product.id, product.name, product.price, product.image, product.description);
            shopItemsContainer.appendChild(card);
        });

        localStorage.setItem("products", JSON.stringify(products));
    }

    // Открытие модального окна просмотра товара
    function openProductModal(product) {
        currentProduct = product;
        currentQuantity = 1;

        quantityElem.textContent = currentQuantity;
        document.getElementById("modal-product-image").src = product.image || "";
        document.getElementById("modal-product-title").textContent = product.name || "Название не указано";
        document.getElementById("modal-product-description").textContent = product.description || "Нет описания";
        const priceElem = document.getElementById("modal-product-price");
        priceElem.textContent = `${parseFloat(product.price).toLocaleString()} ₸`;
        priceElem.setAttribute("data-price", product.price);

        productModal.style.display = "block";
    }

    // Открытие модального окна редактирования
    function openEditModal(product, index) {
        productNameInput.value = product.name || "";
        productPriceInput.value = product.price || "";
        productDescInput.value = product.description || "";
        previewImg.src = product.image || "";
        currentEditIndex = index;
        editProductModal.style.display = "block";
        editProductModal.dataset.productId = product.id;
    }

    // Обновление цены в модальном окне
    function updateModalPrice() {
        const priceElem = document.getElementById("modal-product-price");
        if (currentProduct && priceElem) {
            const price = Number(currentProduct.price);
            const finalPrice = price * currentQuantity;
            priceElem.textContent = `${finalPrice.toLocaleString()} ₸`;
        }
    }

    /* ========== ОБРАБОТЧИКИ СОБЫТИЙ ========== */
    // Добавление нового товара
    addNewProductBtn.addEventListener("click", function () {
        resetEditForm();
        currentEditIndex = null;
        editProductModal.style.display = "block";
        delete editProductModal.dataset.productId;
    });

    // Сохранение товара
    saveProductButton.addEventListener("click", function () {
        const name = productNameInput.value.trim();
        const price = parseFloat(productPriceInput.value.trim()) || 0;
        const description = productDescInput.value.trim();
        let image = previewImg.src;

        if (!name || price <= 0 || (!productImageInput.files[0] && currentEditIndex === null)) {
            alert("Заполните все поля корректно!");
            return;
        }

        if (currentEditIndex === null) {
            const file = productImageInput.files[0];
            const reader = new FileReader();
            reader.onload = function (event) {
                image = event.target.result;
                const newProduct = { id: Date.now().toString(), name, price, description, image };
                products.push(newProduct);
                updateProductList();
                editProductModal.style.display = "none";
                resetEditForm();
            };
            reader.readAsDataURL(file);
        } else {
            const product = products[currentEditIndex];
            product.name = name;
            product.price = price;
            product.description = description;
            const file = productImageInput.files[0];
            if (file) {
                const reader = new FileReader();
                reader.onload = function (event) {
                    product.image = event.target.result;
                    updateProductList();
                    editProductModal.style.display = "none";
                    resetEditForm();
                    currentEditIndex = null;
                };
                reader.readAsDataURL(file);
            } else {
                product.image = image;
                updateProductList();
                editProductModal.style.display = "none";
                resetEditForm();
                currentEditIndex = null;
            }
        }
    });

    // Закрытие модальных окон
    closeEditModalButton.addEventListener("click", function () {
        editProductModal.style.display = "none";
        resetEditForm();
        currentEditIndex = null;
    });

    closeProductModalButton.addEventListener("click", function () {
        productModal.style.display = "none";
    });

    // Количество товара
    decreaseBtn.addEventListener("click", function () {
        if (currentQuantity > 1) {
            currentQuantity--;
            quantityElem.textContent = currentQuantity;
            updateModalPrice();
        }
    });

    increaseBtn.addEventListener("click", function () {
        currentQuantity++;
        quantityElem.textContent = currentQuantity;
        updateModalPrice();
    });

    // Инициализация
    updateProductList();
});

async function loadProducts() {
    const response = await fetch(`/shop/${title}/products`);
    products = await response.json();
    updateProductList();
}

saveProductButton.addEventListener("click", async function () {
    const name = productNameInput.value.trim();
    const price = parseFloat(productPriceInput.value.trim()) || 0;
    const description = productDescInput.value.trim();
    const file = productImageInput.files[0];

    if (!name || price <= 0 || (!file && currentEditIndex === null)) {
        alert("Заполните все поля корректно!");
        return;
    }

    const formData = new FormData();
    formData.append("product", JSON.stringify({ id: Date.now().toString(), name, price, description }));
    if (file) formData.append("image", file);

    await fetch(`/shop/${title}/products`, {
        method: "POST",
        body: formData
    });

    loadProducts();
    editProductModal.style.display = "none";
    resetEditForm();
});

loadProducts(); // Загрузка товаров при старте