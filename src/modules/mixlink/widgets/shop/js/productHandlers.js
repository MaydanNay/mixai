let products = [];
let currentEditIndex = null;
let currentProduct = null;
let currentQuantity = 1;

document.addEventListener("DOMContentLoaded", function () {
    function createProductCard(product, isPreview = false) {
        const card = document.createElement("div");
        card.classList.add("shop-item");
        card.dataset.id = product.id;
        card.dataset.name = product.name;
        card.dataset.price = product.price;
        card.dataset.images = JSON.stringify(product.images);
        card.dataset.description = product.description;
        card.innerHTML = `
            <div class="product-image">
                <img src="${product.images[0]?.url || '/mixlink/widgets/images/defult_product.svg'}" alt="${product.name}">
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
});

// Функция для обновления списка товаров
document.addEventListener("DOMContentLoaded", function () {
    function updateProductList() {
        if (!shopItemsContainer) {
            console.error("shopItemsContainer не найден!");
            return;
        }
        if (!shopContentContainer) {
            console.error("shopContentContainer не найден!");
            return;
        }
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
            const catalogCard = createProductCard(product);
            shopItemsContainer.appendChild(catalogCard);

            const previewCard = createProductCard(product, true);
            shopContentContainer.appendChild(previewCard);
        });
    }
    productImageInput.addEventListener("change", function () {
        console.log("Изображение выбрано:", this.files[0]);
    });
});

document.addEventListener("DOMContentLoaded", function () {
    productImageInput.addEventListener("change", function () {
        const files = productImageInput.files;
        const imagesPreview = document.getElementById("images-preview");
        imagesPreview.innerHTML = "";
        Array.from(files).forEach(file => {
            const reader = new FileReader();
            reader.onload = function (event) {
                const img = document.createElement("img");
                img.src = event.target.result;
                img.alt = "Превью товара";
                img.style.maxWidth = "100px";
                imagesPreview.appendChild(img);
            };
            reader.readAsDataURL(file);
        });
    });
});
