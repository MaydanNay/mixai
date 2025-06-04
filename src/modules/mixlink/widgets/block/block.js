document.addEventListener("DOMContentLoaded", function () {
    // Открытие/закрытие модалок
    const widgets = document.querySelectorAll(".widget");
    widgets.forEach(widget => {
        widget.addEventListener("click", function() {
            const widgetType = this.getAttribute("data-type");

            // Сначала скрываем все модалки
            document.querySelectorAll(".modal-wrapper").forEach(modal => {
                modal.classList.remove("active");
            });

            // А потом открываем нужную
            const modalToShow = document.getElementById(`modal-${widgetType}`);
            if (modalToShow) openModal(modalToShow);
        });
    });

    // Кнопка «Закрыть» у всех модалок
    document.querySelectorAll(".close-modal-button").forEach(button => {
        button.addEventListener("click", () => {
            const modal = button.closest(".modal-wrapper");
            if (modal) closeModal(modal);
        });
    });

    // Закрытие при клике на фон (вне .modal-content)
    document.querySelectorAll(".modal-wrapper").forEach(modal => {
        modal.addEventListener("click", event => {
            if (event.target === modal) {
                closeModal(modal);
            }
        });
        // сразу скрываем все модалки
        modal.classList.remove("active");
    });

    // 2. Выбор размера (Большой / Маленький)
    const sizeButtons = document.querySelectorAll(".size-button");
    const imagePlaceholder = document.getElementById("image-placeholder");
    const hiddenSizeInput = document.getElementById("block-size-value");

    // по умолчанию ставим на large
    imagePlaceholder.classList.add("large");
    hiddenSizeInput.value = "large";

    sizeButtons.forEach(button => {
        button.addEventListener("click", () => {
            // Снимаем класс active со всех кнопок, а этому даём
            sizeButtons.forEach(btn => btn.classList.remove("active"));
            button.classList.add("active");

            // Читаем data-size: "large" или "small"
            const chosenSize = button.dataset.size;
            imagePlaceholder.classList.remove("large", "small");
            imagePlaceholder.classList.add(chosenSize);

            // И пишем в скрытый input
            hiddenSizeInput.value = chosenSize;
        });
    });

    // 3. Preview загруженного файла
    // const fileInput = document.getElementById("block-image");
    // const placeholderImg = document.getElementById("placeholder-img");

    // fileInput.addEventListener("change", () => {
    //     const file = fileInput.files[0];
    //     if (!file) return;
    //     const reader = new FileReader();
    //     reader.onload = e => {
    //         placeholderImg.src = e.target.result;
    //     };
    //     reader.readAsDataURL(file);
    // });

    // 3. Preview загруженного файла
    const fileInput = document.getElementById("block-image");
    const placeholderImg = document.getElementById("placeholder-img");

    fileInput.addEventListener("change", () => {
        const file = fileInput.files[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = e => {
            imagePlaceholder.style.backgroundImage = `url(${e.target.result})`;
            imagePlaceholder.style.backgroundSize = "cover"; // Изображение заполняет весь блок
            imagePlaceholder.style.backgroundPosition = "center"; // Центрирует изображение
            placeholderImg.style.display = "none"; // Скрываем иконку
        };
        reader.readAsDataURL(file);
    });

    // 4. Сабмит формы блока
    const blockForm = document.getElementById("block-form");
    if (blockForm) {
        blockForm.addEventListener("submit", async function (e) {
            e.preventDefault();
            const formData = new FormData(blockForm);

            // Если есть скрытый <input name="mxr"> на странице, можно его добавить:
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
                // После успешного сохранения перезагружаем страницу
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
    setTimeout(() => {
        // Только если нет других открытых .modal-wrapper
        if (!document.querySelector(".modal-wrapper.active")) {
            document.body.classList.remove("modal-open");
            document.body.style.overflow = "auto";
        }
    }, 100);
}