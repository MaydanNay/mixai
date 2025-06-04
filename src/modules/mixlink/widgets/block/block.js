document.addEventListener("DOMContentLoaded", function () {
    // 1. Открытие/закрытие модалок
    const widgets = document.querySelectorAll(".widget");
    widgets.forEach(widget => {
        widget.addEventListener("click", () => {
            const widgetType = this.getAttribute("data-type");

            // Закрываем все модалки перед открытием этого
            document.querySelectorAll(".modal-wrapper").forEach(modal => {
                modal.classList.remove("active");
            });

            // Открываем это модальное окно
            const modalToShow = document.getElementById(`modal-${widgetType}`);
            if (modalToShow) openModal(modalToShow);
        });
    });

    // Кнопка закрытия у всех модалок
    document.querySelectorAll(".close-modal-button").forEach(button => {
        button.addEventListener("click", () => {
            const modal = button.closest(".modal-wrapper");
            if (modal) closeModal(modal);
        });
    });

    // Закрытие при клике вне модалки
    document.querySelectorAll(".modal-wrapper").forEach(modal => {
        modal.addEventListener("click", event => {
            if (event.target === modal) closeModal(modal);
        });
        // сразу скрываем все модалки
        modal.classList.remove("active");
    });

    // 2. Работа выбора размера (Большой / Маленький)
    const sizeButtons = document.querySelectorAll('.size-button');
    const imagePlaceholder = document.getElementById('image-placeholder');
    const hiddenSizeInput = document.getElementById('block-size-value');

    // По умолчанию: large
    imagePlaceholder.classList.add("large");
    hiddenSizeInput.value = "large";

    sizeButtons.forEach(button => {
        button.addEventListener('click', () => {
            // снятие активности со всех кнопок
            sizeButtons.forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');

            // читаем data-size
            const chosenSize = button.dataset.size;
            imagePlaceholder.classList.remove('large', 'small');
            imagePlaceholder.classList.add(chosenSize);

            // записываем в скрытый input
            hiddenSizeInput.value = chosenSize;
        });
    });

    // 3. Preview загруженной картинки
    const fileInput = document.getElementById('block-image');
    const placeholderImg = document.getElementById('placeholder-img');

    fileInput.addEventListener('change', () => {
        const file = fileInput.files[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = e => {
            // Заменяем содержимое .image-placeholder на фактический preview
            placeholderImg.src = e.target.result;
        };
        reader.readAsDataURL(file);
    });

    // Перехват сабмита #block-form
    const blockForm = document.getElementById("block-form");
    if (blockForm) {
        blockForm.addEventListener("submit", async function (e) {
        e.preventDefault();
        const formData = new FormData(blockForm);

        // Передаём mxr, если внутри страницы есть <input name="mxr">
        const mxrValue = document.querySelector("input[name='mxr']")?.value;
        if (mxrValue) formData.append("mxr", mxrValue);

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
            // После успешного сохранения — перезагружаем страницу
            const result = await response.json();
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

    // Принудительное удаление modal-open при закрытии любой модалки
    setTimeout(() => {
        if (!document.querySelectorAll(".modal-wrapper.active")) {
            document.body.classList.remove("modal-open");
            document.body.style.overflow = "auto";
        }
    }, 100);
}