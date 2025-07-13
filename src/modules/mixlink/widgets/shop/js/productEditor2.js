let products = [];
let allFiles = [];
let currentEditIndex = null;

const shopModal = document.getElementById("modal-shop-modal");
const closeShopButton = shopModal?.querySelector(".close-modal-button") ?? null;
const shopWidget = document.querySelector('.widget[data-type="shop"]');
const editorModal = document.getElementById("shop-editor-modal");
const nameInput = document.getElementById("shop-editor-name");
const priceInput = document.getElementById("shop-editor-price");
const quantityInput = document.getElementById("shop-editor-quantity");
const descInput = document.getElementById("shop-editor-description");
const imageInput = document.getElementById("shop-editor-image-input");
const previewImg = document.getElementById("shop-editor-preview-img");
const previewContainer = document.getElementById("shop-editor-preview-imgs");
const saveBtn = editorModal.querySelector("#save-product");
const deleteBtn = editorModal.querySelector(".delete-button");
const closeEditBtn = editorModal.querySelector(".close-modal");
const shopEditorModal = document.getElementById("shop-editor-modal");

const shopEditProductName = document.getElementById("shop-editor-name");
const shopEditProductPrice = document.getElementById("shop-editor-price");
const shopEditProductQuantity = document.getElementById("shop-editor-quantity");
const shopEditProductDesc = document.getElementById("shop-editor-description");
const shopEditorImageInput = document.getElementById("shop-editor-image-input");
const shopEditorPreviewImg = document.getElementById("shop-editor-preview-img");
const shopEditorPreviewImgs = document.getElementById("shop-editor-preview-imgs");
const shopEditorAddMoreBtn = document.getElementById("shop-editor-add-more");
const shopEditorSaveButton = shopEditorModal.querySelector("#save-product");
const shopEditorDeleteButton = shopEditorModal ? shopEditorModal.querySelector(".delete-button") : null;

// Функция для открытия модального окна магазина
function openShopModal() {
    if (shopModal) {
        shopModal.classList.add("visible");
        document.body.classList.add("modal-open");
        document.body.style.overflow = "hidden";
    }
}

// Функция для закрытия модального окна магазина
function closeShopModal() {
    if (shopModal) {
        shopModal.classList.remove("visible");
        setTimeout(() => {
            if (!shopModal.classList.contains("visible")) {
                document.body.classList.remove("modal-open");
                document.body.style.overflow = "auto";
            }
        }, 100);
    }
}

let original = null;
let dragEl   = null;
let offsetX  = 0;
let offsetY  = 0;

// Функция для перемещения элемента перетаскивания
function moveAt(pageX, pageY) {
  dragEl.style.left = `${pageX - offsetX}px`;
  dragEl.style.top  = `${pageY - offsetY}px`;
}

function onPointerDown(e) {
    original = e.currentTarget;
    dragEl = original.cloneNode(true);

    // Рассчитываем смещение относительно курсора
    const rect = original.getBoundingClientRect();
    offsetX = e.clientX - rect.left;
    offsetY = e.clientY - rect.top;

    // Подготовка элемента для перетаскивания
    dragEl.style.position = 'absolute';
    dragEl.style.zIndex = 1000;
    dragEl.style.pointerEvents = 'none';
    document.body.appendChild(dragEl);
    moveAt(e.pageX, e.pageY);

    // Слушатели для перетаскивания
    document.addEventListener('pointermove', onPointerMove);
    document.addEventListener('pointerup', onPointerUp, { once: true });
    e.preventDefault();
}

function onPointerMove(e) {
    moveAt(e.pageX, e.pageY);
    e.preventDefault();
}

function onPointerUp(e) {
    document.removeEventListener('pointermove', onPointerMove);

    // Находим элемент под пальцем:
    const drop = document.elementFromPoint(e.clientX, e.clientY);
    if (drop && drop.tagName === 'IMG' && drop.parentNode === shopEditorPreviewImgs) {
        const from = Number(original.dataset.index);
        const to = Number(drop.dataset.index);
        if (from !== to) {
            const moved = allFiles.splice(from, 1)[0];
            allFiles.splice(to, 0, moved);
            renderThumbnails();
        }
    }
    dragEl.remove();
    dragEl = null;
    original = null;
    e.preventDefault();
}


function renderThumbnails() {
  // 1) Перемещаем кнопку «Загрузить ещё» в начало контейнера, если она там ещё не лежит
  if (shopEditorAddMoreBtn.parentNode !== shopEditorPreviewImgs) {
    shopEditorPreviewImgs.insertBefore(shopEditorAddMoreBtn, shopEditorPreviewImgs.firstChild);
  }

  // 2) Удаляем все старые миниатюры (<img>), но оставляем кнопку
  shopEditorPreviewImgs.querySelectorAll('img').forEach(img => {
    if (img !== shopEditorAddMoreBtn) img.remove();
  });

  // 3) Показываем или прячем кнопку в зависимости от наличия файлов
  shopEditorAddMoreBtn.style.display = allFiles.length ? 'inline-flex' : 'none';

  // 4) Рисуем новые миниатюры после кнопки
  allFiles.forEach(({url}, idx) => {
    const thumb = document.createElement('img');
    thumb.src = url;
    thumb.dataset.index = idx;
    thumb.classList.toggle('active-thumb', idx === 0);
    thumb.style.width = thumb.style.height = '70px';
    thumb.style.objectFit = 'contain';
    thumb.draggable = false;

    // Обработчик клика — меняем большое превью и помечаем активный
    const onClick = () => {
      shopEditorPreviewImg.src = url;
      shopEditorPreviewImgs.querySelectorAll('img').forEach(i => i.classList.remove('active-thumb'));
      thumb.classList.add('active-thumb');
    };
    thumb.addEventListener('click', onClick);

    // Обработчик начала drag’n’drop
    const onDown = e => onPointerDown(e);
    thumb.addEventListener('pointerdown', onDown);

    // Сохраняем ссылки на слушатели, чтобы потом их снять
    thumb.dataset.listeners = JSON.stringify({ click: onClick, pointerdown: onDown });

    shopEditorPreviewImgs.appendChild(thumb);
  });
}


// function renderThumbnails() {
//     shopEditorPreviewImgs.innerHTML = "";

//     // Добавляем кнопку "Добавить ещё" в начало
//     const addMoreBtn = document.createElement("button");
//     addMoreBtn.type = "button";
//     addMoreBtn.id = "shop-editor-add-more";
//     addMoreBtn.setAttribute("aria-label", "Загрузить ещё");

//     const img = document.createElement("img");
//     img.src = "/mixlink/widgets/images/add_more.svg";
//     img.alt = "Загрузить еще";
//     img.style.width = "32px";
//     img.style.height = "32px";
//     img.style.objectFit = "contain";

//     addMoreBtn.appendChild(img);
//     shopEditorPreviewImgs.appendChild(addMoreBtn);

//     // Отображаем превью изображений
//     allFiles.forEach(({ url }, idx) => {
//         const thumb = document.createElement("img");
//         thumb.src = url;
//         thumb.dataset.index = idx;
//         thumb.classList.toggle("active-thumb", idx === 0);
//         thumb.style.width = thumb.style.height = "70px";
//         thumb.style.objectFit = "contain";
//         thumb.draggable = false;

//         const onClick = () => {
//             shopEditorPreviewImg.src = url;
//             shopEditorPreviewImgs.querySelectorAll("img").forEach(img => img.classList.remove('active-thumb'));
//             thumb.classList.add('active-thumb');
//         };
//         const onDown = (e) => onPointerDown(e);

//         thumb.addEventListener("click", onClick);
//         thumb.addEventListener("pointerdown", onDown);
//         shopEditorPreviewImgs.appendChild(thumb);

//         thumb.dataset.listeners = JSON.stringify({ click: onClick, pointerdown: onDown });
//     });
// }



// Функция для сброса формы редактирования товара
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

    shopEditorPreviewImgs.querySelectorAll("img").forEach(thumb => {
        const { click, pointerdown } = JSON.parse(thumb.dataset.listeners || "{}");
        if (click) thumb.removeEventListener("click", click);
        if (pointerdown) thumb.removeEventListener("pointerdown", pointerdown);
    });
}

// Функция для открытия модального окна редактирования товара
function openEditModal(product, index) {
    resetEditForm();
    currentEditIndex = index;
    shopEditorModal.dataset.productId = product.id;

    // Если есть уже загруженные URL — передать их в allFiles
    if (product.images?.length) {
        allFiles = product.images.map(i => ({ id: i.id, url: i.url, file: null }));
        shopEditorPreviewImg.src = allFiles[0].url;
        shopEditorPreviewImg.style.display = "block";
        shopEditorAddMoreBtn.style.display = "inline-block";
        renderThumbnails();
    }
    
    shopEditProductName.value = product.name || "";
    shopEditProductPrice.value = isNaN(Number(product.price)) ? "" : product.price;
    shopEditProductQuantity.value = product.quantity || 1;
    shopEditProductDesc.value = product.description || "";

    shopEditorModal.style.display = "block";
    shopEditorDeleteButton.style.display = product.id ? "block" : "none";
}

// Инициализация обработчиков при старте страницы
function initModalHandlers() {
    shopWidget?.addEventListener('click', openShopModal);
    closeShopButton?.addEventListener('click', closeShopModal);
    shopModal?.addEventListener('click', e => { 
        if (e.target === shopModal) closeShopModal(); 
    });
}