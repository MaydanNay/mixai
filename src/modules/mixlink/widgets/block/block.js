document.addEventListener("DOMContentLoaded", function () {
    const widgets = document.querySelectorAll(".widget");

    widgets.forEach(widget => {
        widget.addEventListener("click", function () {
            const widgetType = this.getAttribute("data-type"); // Узнаём тип виджета

            // Закрываем все модальные окна перед открытием нужного
            document.querySelectorAll(".modal-wrapper").forEach(modal => {
                modal.classList.remove("active");
            });

            // Открываем нужное модальное окно
            const modalToShow = document.getElementById(`modal-${widgetType}`);
            if (modalToShow) {
                openModal(modalToShow);
            }
        });
    });

    // Кнопка закрытия для всех модалок
    document.querySelectorAll(".close-modal-button").forEach(button => {
        button.addEventListener("click", function () {
            const modal = this.closest(".modal-wrapper");
            if (modal) {
                closeModal(modal);
            }
        });
    });

    // Закрытие при клике вне модалки
    document.querySelectorAll(".modal-wrapper").forEach(modal => {
        modal.addEventListener("click", function (event) {
            if (event.target === modal) {
                closeModal(modal);
            }
        });
    });

    // Убеждаемся, что модалки скрыты при загрузке страницы
    document.querySelectorAll(".modal-wrapper").forEach(modal => {
        modal.classList.remove("active");
    });
});

function openModal(modal) {
    modal.classList.add("active");
    document.body.classList.add("modal-open");
}

function closeModal(modal) {
    modal.classList.remove("active");

    // Проверяем, остались ли открытые модалки
    const activeModals = document.querySelectorAll(".modal-wrapper.active");
    if (activeModals.length === 0) {
        document.body.classList.remove("modal-open"); // Только если НЕТ активных модалок
    }
}


function closeModal(modal) {
    modal.classList.remove("active");

    // Принудительное удаление modal-open при закрытии любой модалки
    setTimeout(() => {
        if (document.querySelectorAll(".modal-wrapper.active").length === 0) {
            document.body.classList.remove("modal-open");
            document.body.style.overflow = "auto"; // Разрешаем скролл
        }
    }, 100);
}
const sizeButtons = document.querySelectorAll('.size-button');
const imagePlaceholder = document.querySelector('.image-placeholder');

sizeButtons.forEach(button => {
button.addEventListener('click', () => {
    sizeButtons.forEach(btn => btn.classList.remove('active'));
    button.classList.add('active');

    const size = button.dataset.size;
    imagePlaceholder.classList.remove('small', 'large');
    imagePlaceholder.classList.add(size);
});
});

// по умолчанию ставим .large
imagePlaceholder.classList.add('large');



