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

// Модалка «Редактор товара»
const shopEditorModal = document.getElementById("shop-editor-modal");
const shopEditorCloseButton = shopEditorModal.querySelector(".close-modal");

// Элементы формы редактора
const shopEditProductName = document.getElementById("shop-editor-name");
const shopEditProductPrice = document.getElementById("shop-editor-price");
const shopEditProductQuantity = document.getElementById("shop-editor-quantity");
const shopEditProductDesc = document.getElementById("shop-editor-description");

const shopEditorImageInput = document.getElementById("shop-editor-image-input");
const shopEditorPreviewImg = document.getElementById("shop-editor-preview-img");
const shopEditorPreviewImgs = document.getElementById("shop-editor-preview-imgs");
const shopEditorAddMoreBtn = document.getElementById("shop-editor-add-more");


// Элементы для просмотра товара (модальное окно товара)
// const productModal = document.getElementById("product-modal");
const productModal = document.getElementById("product-modal") || document.getElementById("public-product-modal");
const closeProductModalButton = document.getElementById("close-modal");
const quantityElem = document.getElementById("quantity");
const decreaseBtn = document.getElementById("decrease");
const increaseBtn = document.getElementById("increase");
const addToCartBtn = productModal ? productModal.querySelector(".add-to-cart") : null;

// Элементы кнопок в редакторе товара
const shopEditorSaveButton = shopEditorModal.querySelector("#save-product");
const shopEditorDeleteButton = shopEditorModal ? shopEditorModal.querySelector(".delete-button") : null;

const priceElem = document.getElementById("modal-product-price");

function resetEditForm() {
    if (shopEditProductName) shopEditProductName.value = "";
    if (shopEditProductPrice) shopEditProductPrice.value = "";
    if (shopEditProductQuantity) shopEditProductQuantity.value = 1;
    if (shopEditProductDesc) shopEditProductDesc.value = "";
    if (shopEditorImageInput) shopEditorImageInput.value = "";
    allFiles = []; 
    renderThumbnails();
    
    if (shopEditorModal) shopEditorModal.dataset.productId = "";
    currentEditIndex = null;
    
    // Превью нескольких изображениц
    if (shopEditorPreviewImgs) shopEditorPreviewImgs.innerHTML = "";

    // «Главное» превью - возвращаем дефолт
    if (shopEditorPreviewImg) {
        shopEditorPreviewImg.src = "/mixlink/widgets/images/defult_product.svg";
        shopEditorPreviewImg.style.display = "block";
    }

    // Прячем кнопки
    if (shopEditorAddMoreBtn) shopEditorAddMoreBtn.style.display   = "none";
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