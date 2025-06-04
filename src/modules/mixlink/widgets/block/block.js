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

    // Перехват сабмита #block-form
    const blockForm = document.getElementById("block-form");
    if (blockForm) {
        blockForm.addEventListener("submit", async function (e) {
        e.preventDefault();

        // Собираем FormData: в ней уже есть block_image и block_url
        const formData = new FormData(blockForm);

        // Дополнительно: если вам нужно передать текущий mxr (чтобы сервер понял, 
        // к какому профилю «привязывается» этот блок), сделаем так:
        // допустим, в main.html у вас хранится скрытый input с названием mxr:
        const mxrValue = document.querySelector("input[name='mxr']")?.value;
        if (mxrValue) {
            formData.append("mxr", mxrValue);
        }
        // Также можно добавить прочие поля (links, description и т.д.), 
        // если внести изменения вместе с блоком одним запросом.

        try {
            const response = await fetch("/mixlink/save_block", {
            method: "POST",
            body: formData
            });

            if (!response.ok) {
            const err = await response.json();
            alert("Ошибка при сохранении блока: " + (err.detail || response.statusText));
            return;
            }
            // Блок успешно сохранён — закрываем модалку и перезагружаем страницу, 
            // чтобы пользователь сразу увидел новый блок на public-owner.html
            const result = await response.json();
            // Например, если endpoint вернул { url: "/<mxr>" }, просто рестартуем:
            window.location.href = result.url;
        } catch (error) {
            console.error(error);
            alert("Не удалось сохранить блок, попробуйте позже.");
        }
        });
    }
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