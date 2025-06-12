let products = [];
let currentEditIndex = null;
let currentProduct = null;
let currentQuantity = 1;

function createProductCard(product, isPreview = false) {
    const card = document.createElement("div");
    card.classList.add("shop-item");
    card.dataset.id = product.id;
    card.dataset.name = product.name;
    card.dataset.price = product.price;
    card.dataset.image = product.image;
    card.dataset.description = product.description;
    card.innerHTML = `
        <div class="product-image">
            <img src="${product.image}" alt="${product.name}">
        </div>
        <div class="product-info">
            <p>${product.name}</p>
            <span>${parseFloat(product.price).toLocaleString()} ₸</span>
        </div>
    `;

    card.addEventListener("click", function () {
        if (isPreview) {
            openEditModal(product, products.findIndex(p => p.id === product.id));
        } else {
            openProductModal(product);
        }
    });

    return card;
}

// Функция для обновления списка товаров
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
//         const catalogCard = createProductCard(product);
//         shopItemsContainer.appendChild(catalogCard);

//         const previewCard = createProductCard(product, true);
//         shopContentContainer.appendChild(previewCard);
//     });
// }

function updateProductList() {
    products.sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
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
        const price = parseFloat(product.price);
        const catalogCard = createProductCard(product);
        shopItemsContainer.appendChild(catalogCard);

        const previewCard = createProductCard(product, true);
        shopContentContainer.appendChild(previewCard);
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
