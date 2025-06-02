// Скрипт для загрузки аватара
const avatarInput = document.getElementById('avatar-upload');
const avatarImage = document.querySelector('.avatar');
const widgets = document.querySelectorAll('.widget-body');

// Переменные для хранения названия и описания страницы
widgets.forEach(widget => {
    widget.addEventListener('mouseenter', () => {
        widget.style.cursor = 'grab';
    });
    widget.addEventListener('mouseleave', () => {
        widget.style.cursor = 'default';
    });
});

// Открытие диалога загрузки файла
avatarInput.addEventListener('change', function () {
    const file = this.files[0];
    if (file) {
        const reader = new FileReader();

        reader.onload = function (e) {
            avatarImage.src = e.target.result; // Меняем дефолтное изображение на загруженное
        };
        reader.readAsDataURL(file);
    }
});

// Скрипт для редактирования обложки
// const coverInput = document.getElementById('cover-upload');
// const coverImage = document.querySelector('.profile-cover-image');
// const changeCoverButton = document.getElementById('change-cover-btn');
const saveButton = document.getElementById('save-button');
const zoomSlider = document.getElementById('zoom-slider');

// Переменные для перетаскивания и масштабирования
let isDragging = false;
let startX = 0;
let startY = 0;
let backgroundPosX = 50; // В процентах
let backgroundPosY = 50; // В процентах
let backgroundSize = 100; // В процентах

// Открытие диалога загрузки файла
// changeCoverButton.addEventListener('click', () => coverInput.click());

// Замена обложки
// coverInput.addEventListener('change', function () {
//     const file = this.files[0];

//     if (file) {
//         const reader = new FileReader();

//         reader.onload = function (e) {
//             coverImage.style.backgroundImage = `url(${e.target.result})`;
//             coverImage.style.backgroundSize = `${backgroundSize}%`; // Задаём начальный размер
//             coverImage.style.backgroundPosition = `${backgroundPosX}% ${backgroundPosY}%`; // Центрирование
//         };
//         reader.readAsDataURL(file);
//     }
// });

// Элементы для управления названием и описанием страницы
const pageTitle = document.getElementById('page-title');
const pageDescription = document.getElementById('page-description');
const charCounter = document.getElementById('char-counter');

// Обновление счетчика символов в реальном времени и блокировка ввода при превышении лимита
pageDescription.addEventListener('input', function () {
    if (pageDescription.value.length > 300) {
        pageDescription.value = pageDescription.value.slice(0, 300); // Обрезаем лишние символы
    }
    charCounter.textContent = `${pageDescription.value.length}/300`;
});

pageTitle.addEventListener('input', function () {
    titleValue = pageTitle.value.trim(); // Сохраняем название
    // console.log('Название страницы:', titleValue); // Для теста
});
pageDescription.addEventListener('input', function () {
    descriptionValue = pageDescription.value.trim(); // Сохраняем описание
    // console.log('Описание страницы:', descriptionValue); // Для теста
});

// Функция для автоматического изменения высоты textarea
function autoResizeTextarea(textarea) {
    textarea.style.height = 'auto'; // Сбрасываем высоту
    textarea.style.height = `${textarea.scrollHeight}px`; // Устанавливаем высоту равной содержимому
}

// Привязываем обработчик к вашему `textarea`
pageDescription.addEventListener('input', function () {
    autoResizeTextarea(this);
});

// Устанавливаем высоту при загрузке страницы (если есть начальный текст)
window.addEventListener('load', function () {
    autoResizeTextarea(pageDescription);
});

// Скрипт для открытия модальных окон при клике на виджеты
document.addEventListener("DOMContentLoaded", function () {
    const widgets = document.querySelectorAll(".widget");

    widgets.forEach(widget => {
        widget.addEventListener("click", function () {
            const widgetType = this.getAttribute("data-type"); // Узнаём, какой виджет был нажат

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

    // Закрытие модалок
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
document.addEventListener("DOMContentLoaded", function () {
    function changeTab(tabName) {
        const widgetsTab = document.getElementById("tab-widgets");
        const shopTab = document.getElementById("tab-shop");

        const widgetsIcon = document.getElementById("widgets-icon");
        const shopIcon = document.getElementById("shop-icon");

        const widgetsPanel = document.querySelector(".widgets-panel");
        const shopPanel = document.querySelector(".shop-panel");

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
            widgetsPanel.style.display = "block"; // Показываем контент виджетов
        } else if (tabName === "shop") {
            shopTab.classList.add("active");
            shopIcon.src = "/mixlink/basic/images/bag_active.svg";
            widgetsIcon.src = "/mixlink/basic/images/widgets.svg";
            shopPanel.style.display = "block"; // Показываем контент магазина
        }
    }

    // Назначаем обработчики кликов
    document.getElementById("tab-widgets").addEventListener("click", function () {
        changeTab("widgets");
    });

    document.getElementById("tab-shop").addEventListener("click", function () {
        changeTab("shop");
    });

    // Устанавливаем вкладку "Виджеты" по умолчанию
    changeTab("widgets");

    // === Добавляем свайп-переключение ===
    let startX = 0;
    let endX = 0;
    const tabsContainer = document.querySelector(".tabs-content");

    tabsContainer.addEventListener("touchstart", function (event) {
        startX = event.touches[0].clientX; // Запоминаем начальное касание
    });

    tabsContainer.addEventListener("touchend", function (event) {
        endX = event.changedTouches[0].clientX; // Запоминаем конечное касание

        let diffX = startX - endX;
        if (Math.abs(diffX) > 50) { // Минимальная длина свайпа (50px)
            if (diffX > 0) {
                changeTab("shop"); // Свайп влево → переключаем на магазин
            } else {
                changeTab("widgets"); // Свайп вправо → переключаем на виджеты
            }
        }
    });
});