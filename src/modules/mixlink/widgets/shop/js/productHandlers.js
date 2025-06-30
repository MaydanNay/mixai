let products = [];
let currentEditIndex = null;
let currentProduct = null;
let currentQuantity = 1;

// Функция для создания товаров
function createProductCard(product, isPreview = false) {
    const card = document.createElement("div");
    card.classList.add("shop-item");
    card.dataset.id = product.id;
    card.dataset.name = product.name;
    card.dataset.price = product.price;
    card.dataset.description = product.description;
    // card.dataset.images = JSON.stringify(product.images);

    const imgs = Array.isArray(product.images) ? product.images : (product.images ? [product.images] : []);

    if (imgs.length > 1) {
        card.dataset.images = JSON.stringify(imgs);
    } else if (imgs.length === 1) {
        card.dataset.image = JSON.stringify(imgs[0]);
    }

    const firstUrl = imgs[0]?.url || '/mixlink/widgets/images/defult_product.svg';

    // card.innerHTML = `
    //     <div class="product-image">
    //         <img src="${product.images[0]?.url || '/mixlink/widgets/images/defult_product.svg'}" alt="${product.name}">
    //     </div>
    //     <div class="product-info">
    //         <p>${product.name}</p>
    //         <span>${parseFloat(product.price).toLocaleString()} ₸</span>
    //     </div>
    // `;

    card.innerHTML = `
        <div class="product-image">
            <img src="${firstUrl}" alt="${product.name}">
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
function updateProductList() {
    console.log("shopItemsContainer:", shopItemsContainer);
    console.log("shopContentContainer:", shopContentContainer);
    console.log("Products:", products);
    
    if (!shopItemsContainer || !shopContentContainer) {
        console.error("shopItemsContainer или shopContentContainer не найден!");
        return;
    }

    products.sort((a, b) => new Date(b.created_at) - new Date(a.created_at));

    shopItemsContainer.innerHTML = "";
    shopContentContainer.innerHTML = "";

    // Кнопка «Добавить товар»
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
        shopItemsContainer.appendChild(createProductCard(product));
        shopContentContainer.appendChild(createProductCard(product, true));
    });
}

document.addEventListener("DOMContentLoaded", function () {
    // Подписка на изменение картинки
    productImageInput.addEventListener("change", function () {
        console.log("Изображение выбрано:", this.files[0]);
    });

    productImageInput.addEventListener("change", function () {
        const imagesPreview = document.getElementById("images-preview");
        imagesPreview.innerHTML = "";
        Array.from(productImageInput.files).forEach(file => {
            const reader = new FileReader();
            reader.onload = e => {
                const img = document.createElement("img");
                img.src = e.target.result;
                img.alt = "Превью товара";
                img.style.maxWidth = "100px";
                imagesPreview.appendChild(img);
            };
            reader.readAsDataURL(file);
        });
    });
    updateProductList();
});
