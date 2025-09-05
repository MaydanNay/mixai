let currentProduct = null;
let currentQuantity = 1;
const cart = JSON.parse(localStorage.getItem("cart")) || [];
const productModal = document.getElementById("product-modal") || document.getElementById("public-product-modal");
let mainPreview, imagesPreview, titleElem, descElem, priceElem,
    quantityElem, decreaseBtn, increaseBtn, addToCartBtn, closeBtn;

if (productModal) {
    mainPreview = productModal.querySelector("#main-preview");
    imagesPreview = productModal.querySelector("#images-preview");
    titleElem = productModal.querySelector("#modal-product-title");
    descElem = productModal.querySelector("#modal-product-description");
    priceElem = productModal.querySelector("#modal-product-price");
    quantityElem  = productModal.querySelector("#quantity");
    decreaseBtn = productModal.querySelector("#decrease");
    increaseBtn = productModal.querySelector("#increase");
    addToCartBtn  = productModal.querySelector(".add-to-cart");
    closeBtn = productModal.querySelector("#close-modal");
}

// Функция для обновления итоговой цены в модальном окне товара
// function updateModalPrice() {
//     if (!productModal || !priceElem) return;

//     if (currentProduct && priceElem) {
//         const price = isNaN(Number(currentProduct.price)) ? 0 : Number(currentProduct.price);
//         priceElem.textContent = `${(price * currentQuantity).toLocaleString()} ₸`;
//     }
// }
function updateModalPrice() {
    if (!productModal || !priceElem) return;
    const price = currentProduct ? Number(currentProduct.price) || 0 : 0;
    priceElem.textContent = `${(price * currentQuantity).toLocaleString()} ₸`;
}

// Функция для открытия модального окна товара
function openProductModal(product) {
    if (!productModal) return;

    currentProduct = product;
    currentQuantity = 1;
    quantityElem.textContent = currentQuantity;

    // Заполняем текстовые данные модалки
    if (titleElem) titleElem.textContent = product.name;
    if (descElem) descElem.textContent = product.description;
    if (priceElem) {
        priceElem.textContent = `${Number(product.price || 0).toLocaleString()} ₸`;
        priceElem.dataset.price = product.price;
    }
    updateModalPrice();

    // Галерея изображений
    const imgs = product.images || [];
    if (mainPreview) mainPreview.src = imgs.length ? imgs[0].url 
        : "/mixlink/widgets/images/defult_product.svg";
    if (imagesPreview) { 
        imagesPreview.innerHTML = "";
        imgs.forEach((img, idx) => {
            const thumb = document.createElement("img");
            thumb.src = img.url;
            thumb.dataset.index = idx;
            thumb.classList.toggle("active-thumb", idx === 0);
            thumb.addEventListener("click", () => {
                mainPreview.src = img.url;
                imagesPreview.querySelectorAll("img").forEach(t => t.classList.remove("active-thumb"));
                thumb.classList.add("active-thumb");
            });
            imagesPreview.appendChild(thumb);
        });
    }

    // Показываем модалку
    productModal.style.display = "block";
}

// Обработчики изменения количества и добавления в корзину
function initProductModalHandlers() {
    if (!productModal) return;

    // Закрытие модалки по кнопке
    if (closeBtn) closeBtn.addEventListener("click", () => productModal.style.display = "none");

    // Уменьшение количества
    if (decreaseBtn) decreaseBtn.addEventListener('click', () => {
        if (currentQuantity > 1) {
            currentQuantity--;
            if (quantityElem) quantityElem.textContent = currentQuantity;
            updateModalPrice();
        }
    });

    // Увеличение количества
    if (increaseBtn) increaseBtn.addEventListener('click', () => {
        currentQuantity++;
        if (quantityElem) quantityElem.textContent = currentQuantity;
        updateModalPrice();
    });
}
