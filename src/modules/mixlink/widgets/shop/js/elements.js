let products = []
let allFiles = [];
let currentProduct = null;
let currentEditIndex = null;
let currentQuantity = 1;
let cropper = null;
let isCropping = false;
let mainImageBlob = null;
let originalImageURL = null;

// Элементы для магазина
const shopModal = document.getElementById("modal-shop-modal");
const closeShopButton = shopModal ? shopModal.querySelector('.close-modal-button') : null;
const shopWidget = document.querySelector('.widget[data-type="shop"]');
const shopItemsContainer = document.getElementById("shop-items");
const shopContentContainer = document.querySelector(".shop-content");
const emptyShopMessage = document.getElementById("empty-shop-message");

// Элементы для редактирования и добавления товара
const newAddBtn = document.getElementById("add-new-product");
const editProductModal = document.getElementById("edit-product-modal");
const closeEditModalButton = editProductModal ? editProductModal.querySelector(".close-modal") : null;
const saveProductButton = editProductModal ? editProductModal.querySelector("#save-product") : null;
const productIdInput = document.getElementById("product-id");
const productNameInput = document.getElementById("product-name");
const productPriceInput = document.getElementById("product-price");
const productQuantityInput = document.getElementById("product-quantity");
const productDescInput = document.getElementById("product-description");
const previewLabel = document.getElementById("image-preview");
const addMoreBtn   = document.getElementById("add-more-images");
const productImageInput = document.getElementById("product-image-input");
const previewImg = document.getElementById("preview-img");

// Элементы для настройки изображения
const cropImageBtn = document.getElementById("crop-image-btn");

// Элементы для просмотра товара (модальное окно товара)
const productModal = document.getElementById("product-modal");
const closeProductModalButton = document.getElementById("close-modal");
const decreaseBtn = document.getElementById("decrease");
const increaseBtn = document.getElementById("increase");
const quantityElem = document.getElementById("quantity");
const addToCartBtn = productModal ? productModal.querySelector(".add-to-cart") : null;
const deleteButton = editProductModal ? editProductModal.querySelector(".delete-button") : null;

const imagesPreview = document.getElementById("images-preview");
const priceElem = document.getElementById("modal-product-price");
const deleteBtn = editProductModal.querySelector("#delete-button");