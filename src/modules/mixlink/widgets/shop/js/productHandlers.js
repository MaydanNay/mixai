let products = [];
let currentEditIndex = null;
let currentProduct = null;
let currentQuantity = 1;
let cropper = null;
let isCropping = false;
let mainImageBlob = null;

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
    // let cropper;

    // Обработчик загрузки изображения
    productImageInput.addEventListener("change", function () {
        imagesPreview.innerHTML = "";
        const files = this.files;

        if (files.length > 0) {
            // Сбрасываем состояние обрезки
            if (cropper) {
                cropper.destroy();
                cropper = null;
            }
            cropImageBtn.textContent = "Настроить";
            isCropping = false;
            mainImageBlob = null;

            // Отображаем первое изображение в image-preview
            const reader = new FileReader();
            reader.onload = function (e) {
                previewImg.src = e.target.result;
                previewImg.style.display = "block";
                cropImageBtn.style.display = "block";
                document.getElementById("add-more-images").style.display = "block";
            };
            reader.readAsDataURL(files[0]);

            // Отображаем остальные изображения в images-preview
            for (let i = 1; i < files.length; i++) {
                const imgReader = new FileReader();
                imgReader.onload = function (e) {
                    const img = document.createElement("img");
                    img.src = e.target.result;
                    img.alt = "Превью товара";
                    img.style.maxWidth = "100px"; // Ограничиваем размер превью
                    imagesPreview.appendChild(img);
                };
                imgReader.readAsDataURL(files[i]);
            }
        }
    });

    // Обработчик кнопки "Настроить"
    cropImageBtn.addEventListener("click", function () {
        if (!isCropping) {
            cropper = new Cropper(previewImg, {
                aspectRatio: 1,  // Квадратное соотношение сторон
                viewMode: 1,     // Ограничение области обрезки
                movable: true,   // Можно двигать изображение
                scalable: true,  // Можно масштабировать
                zoomable: true,  // Можно зумить
                rotatable: false // Отключаем вращение
            });
            cropImageBtn.textContent = "Сохранить";
            isCropping = true;
        } else {
            // Сохраняем обрезанное изображение
            cropper.getCroppedCanvas().toBlob(blob => {
                mainImageBlob = blob;
                previewImg.src = URL.createObjectURL(blob);
                cropper.destroy();
                cropper = null;
                cropImageBtn.textContent = "Настроить";
                isCropping = false;
            }, 'image/png');
        }
    });

    // Обработчик сохранения товара
    saveProductButton.addEventListener("click", async function () {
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

//         // Если есть обрезанное изображение
//         if (cropper) {
//             const canvas = cropper.getCroppedCanvas();
//             canvas.toBlob(blob => {
//                 formData.append("product_images", blob, "cropped_image.png");
                
//                 // Добавляем остальные загруженные изображения
//                 Array.from(productImageInput.files).forEach(file => {
//                     formData.append("product_images", file);
//                 });

//                 saveProduct(formData);
//             }, "image/png");
//         } else if (productImageInput.files.length) {
//             // Если нет обрезки, отправляем все загруженные изображения
//             Array.from(productImageInput.files).forEach(file => {
//                 formData.append("product_images", file);
//             });
//             saveProduct(formData);
//         } else {
//             // Если нет изображений, отправляем только данные
//             saveProduct(formData);
//         }
//     });

//     // Добавляем обработчик для кнопки
//     document.getElementById("add-more-images").addEventListener("click", function () {
//         productImageInput.click(); // Триггерим клик на input для выбора файлов
//     });
// });
