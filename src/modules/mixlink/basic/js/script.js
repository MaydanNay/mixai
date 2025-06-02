// Скрипт для загрузки аватара
const avatarInput = document.getElementById('avatar-upload');
const avatarImage = document.querySelector('.avatar');

avatarInput.addEventListener('change', function () {
    const file = this.files[0];
    if (file) {
        const reader = new FileReader();
        reader.onload = function (e) {
            avatarImage.src = e.target.result;
        };
        reader.readAsDataURL(file);
    }
});

// Элементы для управления названием и описанием страницы
const pageTitle = document.getElementById('page-title');
const pageDescription = document.getElementById('page-description');
const charCounter = document.getElementById('char-counter');

// Обновление счетчика символов и блокировка ввода при превышении лимита
pageDescription.addEventListener('input', function () {
    if (pageDescription.value.length > 300) {
        pageDescription.value = pageDescription.value.slice(0, 300);
    }
    charCounter.textContent = `${pageDescription.value.length}/300`;
});

// Сохранение значений (для дальнейшей обработки, если нужно)
pageTitle.addEventListener('input', function () {
    titleValue = pageTitle.value.trim();
});
pageDescription.addEventListener('input', function () {
    descriptionValue = pageDescription.value.trim();
});

// Автоматическое изменение высоты textarea
function autoResizeTextarea(textarea) {
    textarea.style.height = 'auto';
    textarea.style.height = `${textarea.scrollHeight}px`;
}

pageDescription.addEventListener('input', function () {
    autoResizeTextarea(this);
});

window.addEventListener('load', function () {
    autoResizeTextarea(pageDescription);
});

// Скрипт для открытия модальных окон при клике на виджеты
document.addEventListener("DOMContentLoaded", function () {
    const widgets = document.querySelectorAll(".widget");

    widgets.forEach(widget => {
        widget.addEventListener("click", function () {
            const widgetType = this.getAttribute("data-type");

            document.querySelectorAll(".modal-wrapper").forEach(modal => {
                modal.style.display = "none";
            });

            const modalToShow = document.getElementById(`modal-${widgetType}`);
            if (modalToShow) {
                modalToShow.style.display = "flex";
            }
        });
    });

    document.querySelectorAll(".close-modal-button").forEach(button => {
        button.addEventListener("click", function () {
            this.closest(".modal-wrapper").style.display = "none";
        });
    });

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

        widgetsTab.classList.remove("active");
        shopTab.classList.remove("active");

        widgetsPanel.style.display = "none";
        shopPanel.style.display = "none";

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

    document.getElementById("tab-widgets").addEventListener("click", function () {
        changeTab("widgets");
    });

    document.getElementById("tab-shop").addEventListener("click", function () {
        changeTab("shop");
    });

    changeTab("widgets");

    let startX = 0;
    let endX = 0;
    const tabsContainer = document.querySelector(".tabs-content");

    tabsContainer.addEventListener("touchstart", function (event) {
        startX = event.touches[0].clientX;
    });

    tabsContainer.addEventListener("touchend", function (event) {
        endX = event.changedTouches[0].clientX;
        let diffX = startX - endX;
        if (Math.abs(diffX) > 50) {
            if (diffX > 0) {
                changeTab("shop");
            } else {
                changeTab("widgets");
            }
        }
    });
});