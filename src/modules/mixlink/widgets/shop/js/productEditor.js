let products = [];
let allFiles = [];
let currentEditIndex = null;

const shopModal = document.getElementById("modal-shop-modal");
const closeShopButton = shopModal?.querySelector(".close-modal-button") ?? null;
const shopWidget = document.querySelector('.widget[data-type="shop"]');

const shopEditorModal = document.getElementById("shop-editor-modal");
const closeEditBtn = shopEditorModal?.querySelector(".close-modal") ?? null;
const shopEditProductName = document.getElementById("shop-editor-name");
const shopEditProductPrice = document.getElementById("shop-editor-price");
const shopEditProductQuantity = document.getElementById("shop-editor-quantity");
const shopEditProductDesc = document.getElementById("shop-editor-description");
const shopEditorImageInput = document.getElementById("shop-editor-image-input");
const shopEditorPreviewImg = document.getElementById("shop-editor-preview-img");
const shopEditorPreviewImgs = document.getElementById("shop-editor-preview-imgs");
const shopEditorAddMoreBtn = document.getElementById("shop-editor-add-more");
const shopEditorSaveButton = shopEditorModal.querySelector("#save-button");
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
let dragEl = null;
let offsetX = 0;
let offsetY = 0;

// // Функция для перемещения элемента перетаскивания
// function moveAt(pageX, pageY) {
//     dragEl.style.left = `${pageX - offsetX}px`;
//     dragEl.style.top  = `${pageY - offsetY}px`;
// }

// function onPointerDown(e) {
//     original = e.currentTarget;
//     dragEl = original.cloneNode(true);

//     // Рассчитываем смещение относительно курсора
//     const rect = original.getBoundingClientRect();
//     offsetX = e.clientX - rect.left;
//     offsetY = e.clientY - rect.top;

//     // Подготовка элемента для перетаскивания
//     dragEl.style.position = 'absolute';
//     dragEl.style.zIndex = 1000;
//     dragEl.style.pointerEvents = 'none';
//     document.body.appendChild(dragEl);
//     moveAt(e.pageX, e.pageY);

//     // Слушатели для перетаскивания
//     document.addEventListener('pointermove', onPointerMove);
//     document.addEventListener('pointerup', onPointerUp, { once: true });
//     e.preventDefault();
// }

// function onPointerMove(e) {
//     moveAt(e.pageX, e.pageY);
//     e.preventDefault();
// }

// function onPointerUp(e) {
//     document.removeEventListener('pointermove', onPointerMove);
//     const dropWrapper = e.target.closest('.thumbnail-wrapper');
//     if (dropWrapper && shopEditorPreviewImgs.contains(dropWrapper) && original.parentElement === shopEditorPreviewImgs) {
//         const from = Number(original.dataset.index);
//         const wrappers = Array.from(shopEditorPreviewImgs.children);
//         const to = wrappers.indexOf(dropWrapper);
//         if (from !== to && to !== -1) {
//             const moved = allFiles.splice(from, 1)[0];
//             allFiles.splice(to, 0, moved);
//             renderThumbnails();
//         }
//     }
//     dragEl.remove();
//     dragEl = null;
//     original = null;
//     e.preventDefault();
// }

let thumbsSortable = null;

function enableThumbsSorting() {
    // Если уже был инициализирован — уничтожаем старый
    if (thumbsSortable) thumbsSortable.destroy();
    thumbsSortable = Sortable.create(shopEditorPreviewImgs, {
        animation: 300,
        handle: '.thumbnail-wrapper',
        draggable: '.thumbnail-wrapper',
            onEnd: evt => {
            // поменять порядок в allFiles
            const [moved] = allFiles.splice(evt.oldIndex, 1);
            allFiles.splice(evt.newIndex, 0, moved);
            // после пересортировки перерисовать превью
            renderThumbnails();
        }
    });
}


function renderThumbnails() {
    // // Очищаем контейнер
    // shopEditorPreviewImgs.innerHTML = "";

    // 1) Перемещаем кнопку «Загрузить ещё» в начало контейнера, если она там ещё не лежит
    if (shopEditorAddMoreBtn.parentNode !== shopEditorPreviewImgs) {
        shopEditorPreviewImgs.insertBefore(shopEditorAddMoreBtn, shopEditorPreviewImgs.firstChild);
    }

    // 2) Удаляем все старые миниатюры — именно .thumbnail-wrapper, а не все img
    shopEditorPreviewImgs.querySelectorAll('.thumbnail-wrapper').forEach(wrapper => {
        wrapper.remove();
    });

    // // 2) Удаляем все старые миниатюры (<img>), но оставляем кнопку
    // shopEditorPreviewImgs.querySelectorAll('img').forEach(img => {
    //     if (img !== shopEditorAddMoreBtn) img.remove();
    // });

    // 3) Показываем или прячем кнопку в зависимости от наличия файлов
    shopEditorAddMoreBtn.style.display = allFiles.length ? 'inline-flex' : 'none'

    allFiles.forEach(({url}, idx) => {
        const thumb = document.createElement("img");
        thumb.src = url;
        thumb.dataset.index = idx
        thumb.classList.toggle("active-thumb", idx === 0);
        thumb.style.width = thumb.style.height = "70px";
        thumb.style.objectFit = "contain";
        // thumb.style.borderRadius = "8px";
        thumb.draggable = false;

        // Клик для смены активного изображения
        thumb.addEventListener("click", () => {
            e.stopPropagation();

            shopEditorPreviewImg.src = url;
            shopEditorPreviewImgs.querySelectorAll("img").forEach(img => img.classList.remove('active-thumb'));
            thumb.classList.add('active-thumb');
        });
        // thumb.addEventListener("pointerdown", onPointerDown);

        // 2) Кнопка удаления
        const del = document.createElement("button");
        del.textContent = "×";
        del.classList.add("delete-thumb-btn");
        del.addEventListener("click", e => {
            e.stopPropagation();
            allFiles.splice(idx, 1);
            if (shopEditorPreviewImg.src === url) {
                shopEditorPreviewImg.src = allFiles[0]?.url || "/mixlink/widgets/images/defult_product.svg";
            }
            renderThumbnails();
        });

        // 3) Обёртка для позиционирования кнопки
        const wrapper = document.createElement("div");
        wrapper.classList.add("thumbnail-wrapper");
        wrapper.append(thumb, del);

        shopEditorPreviewImgs.appendChild(wrapper);
    });
    // enableThumbsSorting();

}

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
    if (shopEditorAddMoreBtn) shopEditorAddMoreBtn.style.display = "none";

    // shopEditorPreviewImgs.querySelectorAll("img").forEach(thumb => {
    //     const { click, pointerdown } = JSON.parse(thumb.dataset.listeners || "{}");
    //     if (click) thumb.removeEventListener("click", click);
    //     if (pointerdown) thumb.removeEventListener("pointerdown", pointerdown);
    // });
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
    enableThumbsSorting();
}