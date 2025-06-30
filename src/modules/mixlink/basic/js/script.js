// Переменные для перетаскивания и масштабирования
let isDragging = false;
let startX = 0;
let startY = 0;
let endX = 0;
let backgroundPosX = 50;
let backgroundPosY = 50;
let backgroundSize = 100;

// Скрипт для редактирования обложки
const saveButton = document.getElementById('save-button');
// if (saveButton) {
//     saveButton.style.display = "none";
// }

// const zoomSlider = document.getElementById('zoom-slider');
// const widgets = document.querySelectorAll('.widget-body');

// Функция для автоматического изменения высоты textarea
function autoResizeTextarea(textarea) {
    textarea.style.height = 'auto';
    textarea.style.height = `${textarea.scrollHeight}px`;
}

const pageTitle = document.getElementById('page-title');
if (pageTitle) {
    pageTitle.addEventListener('input', function () {
        titleValue = pageTitle.value.trim(); 
    });
}

const pageDescription = document.getElementById('page-description');
if (pageDescription) {
    const charCounter = document.getElementById('char-counter');
    pageDescription.addEventListener('input', function () {
        if (this.value.length > 300) this.value = this.value.slice(0, 300);
        if (charCounter) charCounter.textContent = `${this.value.length}/300`;
        descriptionValue = this.value.trim(); 
        autoResizeTextarea(this);
    });
}

// Устанавливаем высоту при загрузке страницы
window.addEventListener('load', () => {
  if (pageDescription) autoResizeTextarea(pageDescription);
});


// Скрипт для открытия модальных окон при клике на виджеты
document.addEventListener("DOMContentLoaded", function () {
    const widgets = document.querySelectorAll(".widget");
    widgets.forEach(widget => {
        widget.addEventListener("click", function () {
            const widgetType = this.getAttribute("data-type");

            // Закрываем все модальные окна
            document.querySelectorAll(".modal-wrapper").forEach(modal => {
                modal.style.display = "none";
            });

            // Открываем нужное модальное окно
            const modalToShow = document.getElementById(`modal-${widgetType}`);
            if (modalToShow) {
                modalToShow.style.display = "flex";
            }
        });
    });

    // Закрытие модалок по кнопке
    document.querySelectorAll(".close-modal-button").forEach(button => {
        button.addEventListener("click", function () {
            this.closest(".modal-wrapper").style.display = "none";
        });
    });

    // Закрытие при клике вне модалки
    document.querySelectorAll(".modal-wrapper").forEach(modal => {
        modal.addEventListener("click", function (event) {
            if (event.target === modal) {
                modal.style.display = "none";
            }
        });
    });
});

// Скрипт для переключения между вкладками "Виджеты" и "Магазин"
function changeTab(tabName) {
    const widgetsTab = document.getElementById("tab-widgets");
    const shopTab = document.getElementById("tab-shop");
    const widgetsIcon = document.getElementById("widgets-icon");
    const shopIcon = document.getElementById("shop-icon");
    const widgetsPanel = document.querySelector(".widgets-panel");
    const shopPanel = document.querySelector(".shop-panel");
    if (!widgetsTab || !shopTab || !widgetsIcon || !shopIcon || !widgetsPanel || !shopPanel) return;

    // Сбрасываем активные классы у вкладок
    widgetsTab.classList.remove("active");
    shopTab.classList.remove("active");

    // Скрываем оба блока контента
    widgetsPanel.style.display = "none";
    shopPanel.style.display = "none";

    // Активируем выбранную вкладку и контент
    if (tabName === "widgets") {
        widgetsTab.classList.add("active");
        widgetsIcon.src = "/mixlink/basic/images/widgets_active.svg";
        shopIcon.src = "/mixlink/basic/images/bag.svg";
        widgetsPanel.style.display = "block";
    } else if (tabName === "shop") {
        shopTab.classList.add("active");
        shopIcon.src = "/mixlink/basic/images/bag_active.svg";
        widgetsIcon.src = "/mixlink/basic/images/widgets.svg";
        shopPanel.style.display = "block";
    }
}

// Назначаем обработчики кликов
document.addEventListener("DOMContentLoaded", () => {
    const tabW = document.getElementById("tab-widgets");
    if (tabW) tabW.addEventListener("click", function () {
        changeTab("widgets");
    });
    const tabS = document.getElementById("tab-shop");
    if (tabS) tabS.addEventListener("click", function () {
        changeTab("shop");
    });
    changeTab("widgets");
});


// === Добавляем свайп-переключение ===
const tabsContainer = document.querySelector(".tabs-content");
if (tabsContainer) {
    tabsContainer.addEventListener("touchstart", function (event) {
        startX = event.touches[0].clientX; // Запоминаем начальное касание
    });

    tabsContainer.addEventListener("touchend", function (event) {
        endX = event.changedTouches[0].clientX; // Запоминаем конечное касание

        let diffX = startX - endX;
        if (Math.abs(diffX) > 200) { // Минимальная длина свайпа (50px)
            if (diffX > 0) {
                changeTab("shop"); // Свайп влево → переключаем на магазин
            } else {
                changeTab("widgets"); // Свайп вправо → переключаем на виджеты
            }
        }
    });
}