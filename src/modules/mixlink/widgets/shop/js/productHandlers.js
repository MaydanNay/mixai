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

    const imgs = Array.isArray(product.images) ? product.images : (product.images ? [product.images] : []);
    if (imgs.length > 1) {
        card.dataset.images = JSON.stringify(imgs);
    } else if (imgs.length === 1) {
        card.dataset.image = JSON.stringify(imgs[0]);
    }

    const firstUrl = imgs[0]?.url || '/mixlink/widgets/images/defult_product.svg';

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
    const productImageInput = document.getElementById("product-image-input");
    const previewImg = document.getElementById("preview-img");
    const cropImageBtn = document.getElementById("crop-image-btn");
    const saveProductButton = document.getElementById("save-product");
    let cropper;
    // productImageInput.addEventListener("change", function () {
    //     imagesPreview.innerHTML = "";
    //     Array.from(productImageInput.files).forEach(file => {
    //         const reader = new FileReader();
    //         reader.onload = e => {
    //             const img = document.createElement("img");
    //             img.src = e.target.result;
    //             img.alt = "Превью товара";
    //             img.style.maxWidth = "100px";
    //             imagesPreview.appendChild(img);
    //         };

    // Обработчик загрузки изображения
    productImageInput.addEventListener("change", function () {
        const file = this.files[0];
        if (file) {
            const reader = new FileReader();
            reader.onload = function (e) {
                previewImg.src = e.target.result;
                previewImg.style.display = "block";
                cropImageBtn.style.display = "block";
                if (cropper) cropper.destroy();
                cropper = new Cropper(previewImg, { aspectRatio: 1, viewMode: 1 });
            };
            reader.readAsDataURL(file);
        }
        // // Скрываем дефолтное изображение
        // if (previewImg) {
        //     previewImg.style.display = "none";
        // }
    });
    // updateProductList();

    // Обработчик кнопки "Настроить"
    cropImageBtn.addEventListener("click", function () {
        if (cropper) cropper.destroy(); // Уничтожаем предыдущий экземпляр Cropper.js
        cropper = new Cropper(previewImg, {
            aspectRatio: 1, // Соотношение сторон 1:1 (можно изменить)
            viewMode: 1,    // Ограничение области обрезки
            movable: true,
            scalable: true,
            zoomable: true,
            rotatable: false,
            crop: function (event) {
                // Здесь можно добавить дополнительную логику при обрезке
            }
        });
    });

    // Обработчик сохранения товара
    saveProductButton.addEventListener("click", async function () {
        const formData = new FormData(document.getElementById("product-form"));
        if (cropper) {
            const canvas = cropper.getCroppedCanvas();
            canvas.toBlob(blob => {
                formData.append("product_images", blob, "cropped_image.png");
                saveProduct(formData); // Функция saveProduct уже есть в main.js
            }, "image/png");
        } else if (productImageInput.files.length) {
            formData.append("product_images", productImageInput.files[0]);
            saveProduct(formData);
        }
    });

    // Добавляем обработчик для кнопки
    document.getElementById("add-more-images").addEventListener("click", function () {
        productImageInput.click(); // Триггерим клик на input для выбора файлов
    });
});
