let products = []
let allFiles = [];
let currentProduct = null;
let currentEditIndex = null;
let currentQuantity = 1;
let cart = JSON.parse(localStorage.getItem("cart")) || [];

// Переменные для перетаскивания и масштабирования
let original = null;
let dragEl   = null;
let offsetX  = 0;
let offsetY  = 0;

let isDragging = false;
let startX = 0;
let endX = 0;
let backgroundPosX = 50;
let backgroundSize = 100;

// Элементы для магазина
const shopModal = document.getElementById("modal-shop-modal");
const closeShopButton = shopModal ? shopModal.querySelector('.close-modal-button') : null;
const shopWidget = document.querySelector('.widget[data-type="shop"]');
const shopItemsContainer = document.getElementById("shop-items");
const shopContentContainer = document.querySelector(".shop-content");
const emptyShopMessage = document.getElementById("empty-shop-message");

// Элементы для редактирования и добавления товара
const editProductModal = document.getElementById("edit-product-modal");
const closeEditModalButton = editProductModal ? editProductModal.querySelector(".close-modal") : null;
const saveProductButton = editProductModal ? editProductModal.querySelector("#save-product") : null;
const productNameInput = document.getElementById("product-name");
const productPriceInput = document.getElementById("product-price");
const productQuantityInput = document.getElementById("product-quantity");
const productDescInput = document.getElementById("product-description");
const addMoreBtn   = document.getElementById("add-more-images");
const productImageInput = document.getElementById("product-image-input");
const previewImg = document.getElementById("preview-img");

// Элементы для просмотра товара (модальное окно товара)
const productModal = document.getElementById("product-modal");
const closeProductModalButton = document.getElementById("close-modal");
const decreaseBtn = document.getElementById("decrease");
const increaseBtn = document.getElementById("increase");
const quantityElem = document.getElementById("quantity");
const addToCartBtn = productModal ? productModal.querySelector(".add-to-cart") : null;
const deleteButton = editProductModal ? editProductModal.querySelector(".delete-button") : null;

const editPreview = document.getElementById("images-preview-edit");
const priceElem = document.getElementById("modal-product-price");

function resetEditForm() {
    if (productNameInput) productNameInput.value = "";
    if (productPriceInput) productPriceInput.value = "";
    if (productQuantityInput) productQuantityInput.value = 1;
    if (productDescInput) productDescInput.value = "";
    if (productImageInput) productImageInput.value = "";
    allFiles = []; 
    renderThumbnails();
    
    if (editProductModal) {
        editProductModal.dataset.productId = "";
    }
    currentEditIndex = null;
    
    // Превью нескольких изображениц
    if (editPreview) editPreview.innerHTML = "";

    // «Главное» превью - возвращаем дефолт
    if (previewImg) {
        previewImg.src = "/mixlink/widgets/images/defult_product.svg";
        previewImg.style.display = "block";
    }

    // Прячем кнопки
    if (addMoreBtn) addMoreBtn.style.display   = "none";
}

// Функция для проверки состояния пустого магазина
function checkEmptyState() {
    if (emptyShopMessage) {
        emptyShopMessage.style.display = products.length === 0 ? "block" : "none";
    }
}

// Функция для обновления итоговой цены в модальном окне товара
function updateModalPrice() {
    if (currentProduct && priceElem) {
        const price = isNaN(Number(currentProduct.price)) ? 0 : Number(currentProduct.price);
        const finalPrice = price * currentQuantity;
        priceElem.textContent = `${finalPrice.toLocaleString()} ₸`;
    }
}