let currentProduct = null;
let currentQuantity = 1;
const cart = JSON.parse(localStorage.getItem("cart")) || [];

const productModal = document.getElementById("product-modal") || document.getElementById("public-product-modal");
const mainPreview = productModal.querySelector("#main-preview");
const imagesPreview = productModal.querySelector("#images-preview");
const titleElem = productModal.querySelector("#modal-product-title");
const descElem = productModal.querySelector("#modal-product-description");
const priceElem = productModal.querySelector("#modal-product-price");
const quantityElem  = productModal.querySelector("#quantity");
const decreaseBtn = productModal.querySelector("#decrease");
const increaseBtn = productModal.querySelector("#increase");
const addToCartBtn  = productModal.querySelector(".add-to-cart");
const closeBtn = productModal.querySelector("#close-modal");

// Функция для обновления итоговой цены в модальном окне товара
function updateModalPrice() {
    if (!productModal) return;

    if (currentProduct && priceElem) {
        const price = isNaN(Number(currentProduct.price)) ? 0 : Number(currentProduct.price);
        priceElem.textContent = `${(price * currentQuantity).toLocaleString()} ₸`;
    }
}

// Функция для открытия модального окна товара
function openProductModal(product) {
    if (!productModal) return;

    currentProduct = product;
    currentQuantity = 1;
    quantityElem.textContent = currentQuantity;

    // Заполняем текстовые данные модалки
    titleElem.textContent = product.name;
    descElem.textContent = product.description;
    priceElem.textContent = `${Number(product.price).toLocaleString()} ₸`;
    priceElem.dataset.price = product.price;
    updateModalPrice();


    // 1) Сразу подставить главное превью первым изображением
    if (mainPreview) {
        mainPreview.src = imgs.length ? imgs[0].url : "/mixlink/widgets/images/defult_product.svg";
    }

    // Галерея изображений
    imagesPreview.innerHTML = "";
    const imgs = product.images || [];
    imgs.forEach((img, idx) => {
        const thumb = document.createElement("img");
        thumb.src = img.url;
        thumb.dataset.index = idx;
        thumb.classList.toggle("active-thumb", idx === 0);

        // При клике показываем выбранное изображение
        thumb.addEventListener("click", () => {
            mainPreview.src = img.url;
            imagesPreview.querySelectorAll("img").forEach(t => t.classList.remove("active-thumb"));
            thumb.classList.add("active-thumb");
        });
        imagesPreview.appendChild(thumb);
    });

    // Показываем модалку
    productModal.style.display = "block";
}


// Обработчики изменения количества и добавления в корзину
function initProductModalHandlers() {
    if (!productModal) return;

    // Закрытие модалки по кнопке
    closeBtn.addEventListener("click", () => {
        productModal.style.display = "none";
    });

    // Уменьшение количества
    decreaseBtn.addEventListener('click', () => {
        if (currentQuantity > 1) {
            currentQuantity--;
            quantityElem.textContent = currentQuantity;
            updateModalPrice();
        }
    });

    // Увеличение количества
    increaseBtn.addEventListener('click', () => {
        currentQuantity++;
        quantityElem.textContent = currentQuantity;
        updateModalPrice();
    });

    // Добавление товара в корзину
    addToCartBtn.addEventListener('click', () => {
        if (!currentProduct) return;

        const existing = cart.find(item => item.id === currentProduct.id);
        if (existing) existing.quantity += currentQuantity;
        else cart.push({ ...currentProduct, quantity: currentQuantity });

        // Сохраняем корзину в localStorage
        localStorage.setItem('cart', JSON.stringify(cart));
        showNotification(`Товар "${currentProduct.name}" добавлен в корзину!`);
        productModal.style.display = 'none';
        updateCartUI();
    });
}
