document.addEventListener("DOMContentLoaded", function () {
    // Открытие/закрытие модалок
    const widgets = document.querySelectorAll(".widget");
    widgets.forEach(widget => {
        widget.addEventListener("click", function() {
            const widgetType = this.getAttribute("data-type");

            // Закрываем все текущие модалки
            document.querySelectorAll(".modal-wrapper").forEach(modal => {
                modal.classList.remove("active");
            });

            // Ищем модалку по id="modal-<тип>"
            const modalToShow = document.getElementById(`modal-${widgetType}`);
            if (!modalToShow) return;

            // Если это блок, сбрасываем форму чтобы «Большой» сразу был активен
            if (widgetType === 'block') {
                resetBlockForm();
            }
            openModal(modalToShow);

            // if (widgetType !== 'block') {
            //     document.querySelectorAll(".modal-wrapper").forEach(modal => {
            //         modal.classList.remove("active");
            //     });
            //     const modalToShow = document.getElementById(`modal-${widgetType}`);
            //     if (modalToShow) {
            //         if (widgetType === 'block') {
            //             resetBlockForm();
            //         }
            //         openModal(modalToShow);
            //     }
            // }
        });
    });

    // Закрытие модалки по крестику
    document.querySelectorAll(".close-modal-button").forEach(button => {
        button.addEventListener("click", () => {
            const modal = button.closest(".modal-wrapper");
            if (modal) closeModal(modal);
        });
    });

    // Закрываем модалку при клике вне контента
    document.querySelectorAll(".modal-wrapper").forEach(modal => {
        modal.addEventListener("click", event => {
            if (event.target === modal) closeModal(modal);
        });
        modal.classList.remove("active");
    });

    // Функция для очистки/инициализации формы блока
    function resetBlockForm() {
        const blockForm = document.getElementById("block-form");
        const imagePlaceholder = document.getElementById("image-placeholder");
        const placeholderImg = document.getElementById("placeholder-img");
        const sizeButtons = blockForm.querySelectorAll(".size-button");
        const hiddenSizeInput = document.getElementById("block-size-value");
        const blockUrlInput = blockForm.querySelector('input[name="block_url"]');
        const bgPositionInput = document.getElementById("bg-position-value");
        const blockIdInput = document.getElementById("block-id-value");
        const changeImageBtn = blockForm.querySelector(".change-image-btn");
        const deleteBlockBtn = blockForm.querySelector(".delete-block-btn");
        // const blockSizeInput = document.getElementById("block-size-value");

        // Сбрасываем форму и всё, что было загружено
        blockForm.reset();
        imagePlaceholder.style.backgroundImage = '';
        imagePlaceholder.style.backgroundPosition = 'center';

        // Сразу ставим класс large
        imagePlaceholder.classList.remove("large", "small");
        imagePlaceholder.classList.add("large");
        placeholderImg.style.display = "block";
        changeImageBtn.style.display = "none";
        blockUrlInput.value = '';
        hiddenSizeInput.value = 'large';
        // blockSizeInput.value = 'large';
        bgPositionInput.value = 'center';
        blockIdInput.value = '';

        // Устанавливаем у кнопок переключения активный только «large»
        sizeButtons.forEach(btn => btn.classList.toggle("active", btn.dataset.size === "large"));
        deleteBlockBtn.style.display = "none";

        // Если где-то лежал input[name="existing_image"], удаляем
        const existingImageInput = blockForm.querySelector('input[name="existing_image"]');
        if (existingImageInput) {
            existingImageInput.remove();
        }
    }

     // Сразу после загрузки страницы: добавляем «large» к imagePlaceholder и hidden-полю
    const sizeButtons = document.querySelectorAll(".size-button");
    const imagePlaceholder = document.getElementById("image-placeholder");
    const hiddenSizeInput = document.getElementById("block-size-value");
    imagePlaceholder.classList.add("large");
    hiddenSizeInput.value = "large";

    // Обработчики клика по кнопкам «Большой/Маленький»
    sizeButtons.forEach(button => {
        button.addEventListener("click", () => {
            sizeButtons.forEach(btn => btn.classList.remove("active"));
            button.classList.add("active");
            const chosenSize = button.dataset.size;
            imagePlaceholder.classList.remove("large", "small");
            imagePlaceholder.classList.add(chosenSize);
            hiddenSizeInput.value = chosenSize;
        });
    });

    // Загрузка изображения
    const fileInput = document.getElementById("block-image");
    const changeImageBtn = document.querySelector(".change-image-btn");
    const placeholderImg = document.getElementById("placeholder-img");

    imagePlaceholder.addEventListener("click", () => {
        if (!imagePlaceholder.style.backgroundImage) {
            fileInput.click();
        }
    });

    changeImageBtn.addEventListener("click", () => {
        fileInput.click();
    });

    fileInput.addEventListener("change", () => {
        const file = fileInput.files[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = e => {
            const img = new Image();
            img.onload = () => {
                imagePlaceholder.dataset.naturalWidth = img.width;
                imagePlaceholder.dataset.naturalHeight = img.height;
                imagePlaceholder.style.backgroundImage = `url(${e.target.result})`;
                imagePlaceholder.style.backgroundSize = "cover";
                imagePlaceholder.style.backgroundPosition = "center";
                placeholderImg.style.display = "none";
                changeImageBtn.style.display = "block";
            };
            img.src = e.target.result;
        };
        reader.readAsDataURL(file);
    });

    // Перетаскивание изображения
    let isDragging = false;
    let startX, startY, initialX, initialY;

    imagePlaceholder.addEventListener('mousedown', (e) => {
        if (!imagePlaceholder.style.backgroundImage) return;
        isDragging = true;
        startX = e.clientX;
        startY = e.clientY;
        const bgPos = imagePlaceholder.style.backgroundPosition.split(' ');
        initialX = parseInt(bgPos[0]) || 0;
        initialY = parseInt(bgPos[1]) || 0;

        const containerWidth = imagePlaceholder.clientWidth;
        const containerHeight = imagePlaceholder.clientHeight;
        const naturalWidth = parseInt(imagePlaceholder.dataset.naturalWidth);
        const naturalHeight = parseInt(imagePlaceholder.dataset.naturalHeight);

        if (naturalWidth && naturalHeight) {
            const scale = Math.max(containerWidth / naturalWidth, containerHeight / naturalHeight);
            const scaledWidth = naturalWidth * scale;
            const scaledHeight = naturalHeight * scale;
            const minX = containerWidth - scaledWidth;
            const minY = containerHeight - scaledHeight;
            imagePlaceholder.dataset.minX = minX;
            imagePlaceholder.dataset.minY = minY;
        }
    });

    document.addEventListener('mousemove', (e) => {
        if (!isDragging) return;
        const dx = e.clientX - startX;
        const dy = e.clientY - startY;
        let newX = initialX + dx;
        let newY = initialY + dy;

        const minX = parseFloat(imagePlaceholder.dataset.minX) || 0;
        const minY = parseFloat(imagePlaceholder.dataset.minY) || 0;
        newX = Math.max(minX, Math.min(0, newX));
        newY = Math.max(minY, Math.min(0, newY));

        imagePlaceholder.style.backgroundPosition = `${newX}px ${newY}px`;
    });

    document.addEventListener('mouseup', () => {
        isDragging = false;
    });

    // Удаление блока
    const deleteBlockBtn = document.querySelector(".delete-block-btn");
    if (deleteBlockBtn) {
        deleteBlockBtn.addEventListener("click", async () => {
            const blockId = document.getElementById("block-id-value").value;
            console.log("Попытка удалить блок с index:", blockId);
            if (!blockId) return;

            if (confirm("Вы уверены, что хотите удалить этот блок?")) {
                try {
                    const response = await fetch(`/mixlink/delete_block`, {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ id: blockId })
                    });
                    if (!response.ok) {
                        const err = await response.json();
                        console.error("Ошибка сервера:", err);
                        alert("Ошибка при удалении блока: " + (err.detail || response.statusText));
                        return;
                    }
                    window.location.reload(); // Перезагружаем страницу после удаления
                } catch (error) {
                    console.error(error);
                    alert("Не удалось удалить блок, попробуйте позже.");
                }
            }
        });
    }

    
    // Сабмит формы
    const blockForm = document.getElementById("block-form");
    if (blockForm) {
        blockForm.addEventListener("submit", async function (e) {
            e.preventDefault();

            const fileInput = document.getElementById("block-image");
            const file = fileInput.files[0];
            const blockId = document.getElementById("block-id-value").value;

            if (!blockId && !file) {
                alert("Для нового блока необходимо загрузить изображение.");
                return;
            }

            const blockUrlInput = blockForm.querySelector('input[name="block_url"]');
            const url = blockUrlInput.value.trim();

            // Проверка, начинается ли URL с http:// или https://
            if (url && !/^https?:\/\//i.test(url)) {
                alert("URL должен начинаться с http:// или https://");
                return;
            }

            // Логика отправки формы остается без изменений
            const bgPos = imagePlaceholder.style.backgroundPosition.split(' ');
            const bgX = bgPos[0] || '0px';
            const bgY = bgPos[1] || '0px';
            document.getElementById("bg-position-value").value = `${bgX} ${bgY}`;

            const formData = new FormData(blockForm);
            const mxrValue = document.querySelector("input[name='mxr']")?.value;
            if (mxrValue) formData.append("mxr", mxrValue);
            try {
                console.log("Отправка данных:", [...formData.entries()]);
                const response = await fetch("/mixlink/save_block", {
                    method: "POST",
                    body: formData
                });
                if (!response.ok) {
                    const err = await response.json();
                    alert(`Ошибка: ${err.detail || 'Не удалось сохранить блок'}`);
                    return;
                }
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
        if (!document.querySelector(".modal-wrapper.active")) {
            document.body.classList.remove("modal-open");
            document.body.style.overflow = "auto";
        }
    }, 100);
}