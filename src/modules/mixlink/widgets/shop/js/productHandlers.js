// let products = JSON.parse(localStorage.getItem("products")) || [];
// let currentEditIndex = null;
// let currentProduct = null;
// let currentQuantity = 1;

// // Функция для создания карточки товара
// function createProductCard(id, name, price, image, description, isPreview = false) {
//     const card = document.createElement("div");
//     card.classList.add("shop-item");
//     card.dataset.id = id;
//     card.dataset.name = name;
//     card.dataset.price = price;
//     card.dataset.image = image;
//     card.dataset.description = description;
    
//     card.innerHTML = `
//         <div class="product-image">
//             <img src="${image}" alt="${name}">
//         </div>
//         <div class="product-info">
//             <p>${name}</p>
//             <span>${parseFloat(price).toLocaleString()} ₸</span>
//         </div>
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

// // Функция для обновления списка товаров
// function updateProductList() {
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
//         const price = parseFloat(product.price);
//         const catalogCard = createProductCard(product.id, product.name, price, product.image, product.description);
//         shopItemsContainer.appendChild(catalogCard);

//         const previewCard = createProductCard(product.id, product.name, price, product.image, product.description, true);
//         shopContentContainer.appendChild(previewCard);
//     });

//     localStorage.setItem("products", JSON.stringify(products));
// }






let products = [];        // Список товаров получаем с сервера
let currentProduct = null;
let currentQuantity = 1;

// Функция для создания карточки товара
function createProductCard(product, isPreview = false) {
    const { id, name, price, image, description, quantity } = product;
    const card = document.createElement("div");
    card.classList.add("shop-item");
    card.dataset.id = id;
    card.dataset.name = name;
    card.dataset.price = price;
    card.dataset.image = image;
    card.dataset.description = description;
    card.dataset.quantity = quantity;

    card.innerHTML = `
        <div class="product-image">
            <img src="${image || '/mixlink/widgets/images/defult_product.svg'}" alt="${name}">
        </div>
        <div class="product-info">
            <p>${name}</p>
            <span>${parseFloat(price).toLocaleString()} ₸</span>
        </div>
    `;

    card.addEventListener("click", function () {
        if (isPreview) {
            // Запускаем редактирование
            openEditModal(product);
        } else {
            // Открываем «Просмотр/покупка»
            openProductModal(product);
        }
    });

    return card;
}

// Функция для обновления списка товаров на странице
function updateProductList() {
    // Сортируем по дате создания: допустим, уже отсортировано на бэкенде,
    // но если нужно – можно сортировать по id (UUID не гарантирует порядок),
    // поэтому лучше сортировать после fetch, если бэкенд не сортирует.
    shopItemsContainer.innerHTML   = "";
    shopContentContainer.innerHTML = "";

    // Кнопка «Добавить товар»
    const addBtn = document.createElement("button");
    addBtn.classList.add("add_product");
    addBtn.id = "add-new-product";
    addBtn.innerHTML = `<img src="/mixlink/widgets/images/add_product.svg" alt="Добавить товар">`;
    addBtn.addEventListener("click", function () {
        openEditModal(null);
    });
    shopContentContainer.appendChild(addBtn);

    checkEmptyState();

    // Пройтись по массиву products (который обновился после fetch или save/delete)
    products.forEach((product) => {
        const catalogCard = createProductCard(product, false);
        shopItemsContainer.appendChild(catalogCard);

        const previewCard = createProductCard(product, true);
        shopContentContainer.appendChild(previewCard);
    });
}
