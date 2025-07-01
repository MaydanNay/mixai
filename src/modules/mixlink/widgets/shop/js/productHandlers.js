// let products = [];
// let currentEditIndex = null;
// let currentProduct = null;
// let currentQuantity = 1;
// let cropper = null;
// let isCropping = false;
// let mainImageBlob = null;
// let originalImageURL = null;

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
    const imagesPreview = document.getElementById("images-preview");

    let originalImageURL = null;
    let cropper          = null;
    let isCropping       = false;
    let mainImageBlob    = null;

    // Загрузка изображения
    productImageInput.addEventListener("change", function () {
        imagesPreview.innerHTML = "";
        const files = this.files;
        if (!files.length) return;

        // Сохраняем оригинал и показываем превью
        const reader = new FileReader();
        reader.onload = e => {
            originalImageURL = e.target.result;
            previewImg.src = originalImageURL;
            previewImg.style.display = "block";
            cropImageBtn.style.display = "inline-block";
            document.getElementById("add-more-images").style.display = "inline-block";
        
            // Сбрасываем состояние обрезки
            if (cropper) {
                cropper.destroy();
                cropper = null;
            }
            isCropping = false;
            mainImageBlob = null;
            cropImageBtn.textContent = "Настроить";
        };
        reader.readAsDataURL(files[0]);

        // Отображаем остальные изображения в images-preview
        for (let i = 1; i < files.length; i++) {
            const imgReader = new FileReader();
            imgReader.onload = ev => {
                const img = document.createElement("img");
                img.src = ev.target.result;
                img.alt = "Превью товара";
                img.style.maxWidth = "100px"; // Ограничиваем размер превью
                imagesPreview.appendChild(img);
            };
            imgReader.readAsDataURL(files[i]);
        }
    });

    // Обработчик кнопки "Настроить"
    cropImageBtn.addEventListener("click", function () {
        if (!isCropping) {
            previewImg.src = originalImageURL;
            cropper = new Cropper(previewImg, {
                aspectRatio: 1,
                viewMode: 2,            // рамка не выйдет за границы
                dragMode: 'none',       // нельзя создавать новую рамку
                movable: false,         // само изображение не двигается
                scalable: false,        // нельзя масштабировать изображение
                zoomable: false,        // зум отключён
                rotatable: false,
                cropBoxMovable: true,   // рамку можно двигать
                cropBoxResizable: false,// размер рамки фиксирован
                toggleDragModeOnDblclick: false,
                ready() {
                    this.setCropBoxData({ width: 300, height: 300 }); 
                }
            });
            cropImageBtn.textContent = "Сохранить";
            isCropping = true;
        } else {
            // Сохраняем обрезанное изображение
            cropper.getCroppedCanvas().toBlob(blob => {
                mainImageBlob = blob;
                cropper.destroy();
                cropper = null;
                cropImageBtn.textContent = "Настроить";
                isCropping = false;
            }, 'image/png');
        }
    });

    // Обработчик сохранения товара
    saveProductButton.addEventListener("click", () => {
        const formData = new FormData();
        formData.append('product_name', productNameInput.value.trim());
        formData.append('product_price', parseFloat(productPriceInput.value.trim()) || 0);
        formData.append('product_quantity', parseInt(productQuantityInput.value.trim(), 10) || 1);
        formData.append('product_description', productDescInput.value.trim());
        if (productIdInput.value) formData.append('product_id', productIdInput.value);
        
        // Добавляем главное изображение
        if (mainImageBlob) {
            formData.append("product_images", mainImageBlob, "main_image.png");
        } else if (productImageInput.files.length > 0) {
            formData.append("product_images", productImageInput.files[0]);
        }

        // Добавляем дополнительные изображения
        for (let i = 1; i < productImageInput.files.length; i++) {
            formData.append("product_images", productImageInput.files[i]);
        }
        
        saveProduct(formData);
    });

    // Кнопка "Загрузить еще изображение"
    document.getElementById("add-more-images").addEventListener("click", function () {
        productImageInput.click();
    });
});