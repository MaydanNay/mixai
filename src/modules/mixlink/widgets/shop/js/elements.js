// // Элементы для магазина
// const shopModal = document.getElementById("modal-shop-modal");
// const shopWidget = document.querySelector('.widget[data-type="shop"]');
// const closeShopButton = shopModal ? shopModal.querySelector('.close-modal-button') : null;
// const shopItemsContainer = document.getElementById("shop-items");
// const shopContentContainer = document.querySelector(".shop-content");
// const emptyShopMessage = document.getElementById("empty-shop-message");

// // Элементы для редактирования/добавления товара
// const editProductModal = document.getElementById("edit-product-modal");
// const closeEditModalButton = editProductModal ? editProductModal.querySelector(".close-modal") : null;
// const saveProductButton = editProductModal ? editProductModal.querySelector("#save-product") : null;
// const productNameInput = document.getElementById("product-name");
// const productPriceInput = document.getElementById("product-price");
// const productDescInput = document.getElementById("product-description");
// const productImageInput = document.getElementById("product-image");
// const previewImg = document.getElementById("preview-img");

// // Элементы для просмотра товара (модальное окно товара)
// const productModal = document.getElementById("product-modal");
// const closeProductModalButton = document.getElementById("close-modal");
// const decreaseBtn = document.getElementById("decrease");
// const increaseBtn = document.getElementById("increase");
// const quantityElem = document.getElementById("quantity");
// const addToCartBtn = productModal ? productModal.querySelector(".add-to-cart") : null;

// const deleteButton = editProductModal ? editProductModal.querySelector(".delete-button") : null;



// Элементы для магазина
const shopModal            = document.getElementById("modal-shop-modal");
const shopWidget           = document.querySelector('.widget[data-type="shop"]');
const closeShopButton      = shopModal ? shopModal.querySelector('.close-modal-button') : null;
const shopItemsContainer   = document.getElementById("shop-items");
const shopContentContainer = document.querySelector(".shop-content");
const emptyShopMessage     = document.getElementById("empty-shop-message");

// Элементы для редактирования/добавления товара
const editProductModal     = document.getElementById("edit-product-modal");
const closeEditModalButton = editProductModal ? editProductModal.querySelector(".close-modal") : null;
const saveProductButton    = editProductModal ? editProductModal.querySelector("#save-product") : null;
const deleteButton         = editProductModal ? editProductModal.querySelector(".delete-button") : null;

const productNameInput     = document.getElementById("product-name");
const productPriceInput    = document.getElementById("product-price");
const productQuantityInput = document.getElementById("product-quantity");
const productDescInput     = document.getElementById("product-description");
const productImageInput    = document.getElementById("product-image");
const previewImg           = document.getElementById("preview-img");
// Скрытый input для product_id внутри формы
const productIdInput       = document.getElementById("product_id");

// Элементы для просмотра товара (модальное окно товара)
const productModal            = document.getElementById("product-modal");
const closeProductModalButton = document.getElementById("close-modal");
const decreaseBtn             = document.getElementById("decrease");
const increaseBtn             = document.getElementById("increase");
const quantityElem            = document.getElementById("quantity");
const addToCartBtn            = productModal ? productModal.querySelector(".add-to-cart") : null;

// Ссылка на саму форму
const productForm = document.getElementById("product-form");
