document.addEventListener("DOMContentLoaded", function () {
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

        // Сбрасываем форму и всё, что было загружено
        blockForm.reset();
        imagePlaceholder.style.backgroundImage = '';
        // imagePlaceholder.style.backgroundPosition = 'center';
        imagePlaceholder.style.backgroundPosition = '0px 0px';

        // Сразу ставим класс large
        imagePlaceholder.classList.remove("large", "small");
        imagePlaceholder.classList.add("large");
        placeholderImg.style.display = "block";
        changeImageBtn.style.display = "none";
        blockUrlInput.value = '';
        hiddenSizeInput.value = 'large';
        // bgPositionInput.value = 'center';
        bgPositionInput.value = '0px 0px';
        imagePlaceholder.style.backgroundPosition = '0px 0px';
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

    // Открытие / закрытие модалок
    const widgets = document.querySelectorAll(".widget");
    widgets.forEach(widget => {
        widget.addEventListener("click", function() {
            const widgetType = this.getAttribute("data-type");
            const blockId = this.getAttribute("data-id");

            // Закрываем все текущие модалки
            document.querySelectorAll(".modal-wrapper").forEach(modal => {
                modal.classList.remove("active");
            });

            const modalToShow = document.getElementById(`modal-${widgetType}`);
            if (!modalToShow) return;

            if (widgetType === 'image') {
                if (blockId) {
                    // Загружаем данные существующего блока
                    const existingImage = widget.dataset.image;
                    const blockForm = document.getElementById("block-form");
                    const imagePlaceholder = document.getElementById("image-placeholder");
                    const placeholderImg = document.getElementById("placeholder-img");
                    const changeImageBtn = blockForm.querySelector(".change-image-btn");
                    const blockUrlInput = blockForm.querySelector('input[name="block_url"]');
                    const sizeButtons = blockForm.querySelectorAll(".size-button");
                    const hiddenSizeInput = document.getElementById("block-size-value");
                    const bgPositionInput = document.getElementById("bg-position-value");
                    const blockIdInput = document.getElementById("block-id-value");
                    const deleteBlockBtn = blockForm.querySelector(".delete-block-btn");

                    if (existingImage) {
                        // Добавляем скрытое поле existing_image
                        const input = document.createElement('input');
                        input.type = 'hidden';
                        input.name = 'existing_image';
                        input.value = existingImage;
                        blockForm.appendChild(input);

                        // Устанавливаем изображение в placeholder
                        imagePlaceholder.style.backgroundImage = `url(${existingImage})`;
                        imagePlaceholder.style.backgroundPosition = widget.dataset.bgPosition || 'center center';
                        placeholderImg.style.display = "none";
                        changeImageBtn.style.display = "block";

                        // Заполняем остальные поля
                        blockUrlInput.value = widget.dataset.url || '';
                        const size = widget.dataset.size || 'large';
                        sizeButtons.forEach(btn => btn.classList.toggle("active", btn.dataset.size === size));
                        imagePlaceholder.classList.remove("large", "small");
                        imagePlaceholder.classList.add(size);
                        hiddenSizeInput.value = size;
                        bgPositionInput.value = widget.dataset.bgPosition || 'center center';
                        blockIdInput.value = blockId;
                        deleteBlockBtn.style.display = "block";
                    }
                } else {
                    resetBlockForm();
                }
            }
            openModal(modalToShow);
        });
    });

    // Закрытие модалки по крестику
    document.querySelectorAll(".close-modal-button").forEach(button => {
        button.addEventListener("click", () => {
            const modal = button.closest(".modal-wrapper");
            if (modal) {
                closeModal(modal);
                resetBlockForm();
            }
        });
    });

    // Закрываем модалку при клике вне контента
    document.querySelectorAll(".modal-wrapper").forEach(modal => {
        modal.addEventListener("click", event => {
            if (event.target === modal) closeModal(modal);
        });
        modal.classList.remove("active");
    });

    // Сразу после загрузки страницы: добавляем «large» к imagePlaceholder и hidden-полю
    const sizeButtons = document.querySelectorAll(".size-button");
    const imagePlaceholder = document.getElementById("image-placeholder");
    const hiddenSizeInput = document.getElementById("block-size-value");
    imagePlaceholder.classList.add("large");
    hiddenSizeInput.value = "large";

    // Обработчики клика по кнопкам «Большой / Маленький»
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
                // imagePlaceholder.style.backgroundPosition = "center";
                imagePlaceholder.style.backgroundPosition = "0px 0px";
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

        const match = imagePlaceholder.style.backgroundPosition.match(/(-?\d+)px\s+(-?\d+)px/);
        initialX = match ? parseInt(match[1], 10) : 0;
        initialY = match ? parseInt(match[2], 10) : 0;

        const containerWidth = imagePlaceholder.clientWidth;
        const containerHeight = imagePlaceholder.clientHeight;
        const naturalWidth = parseInt(imagePlaceholder.dataset.naturalWidth) || 0;
        const naturalHeight = parseInt(imagePlaceholder.dataset.naturalHeight) || 0;

        if (naturalWidth > 0 && naturalHeight > 0) {
            const scale = Math.max(containerWidth / naturalWidth, containerHeight / naturalHeight);
            const scaledWidth = naturalWidth * scale;
            const scaledHeight = naturalHeight * scale;
            const minX = containerWidth - scaledWidth;
            const minY = containerHeight - scaledHeight;
            imagePlaceholder.dataset.minX = minX;
            imagePlaceholder.dataset.minY = minY;
        } else {
            imagePlaceholder.dataset.minX = 0;
            imagePlaceholder.dataset.minY = 0;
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
    const deleteBlockBtn = document.getElementById("delete-image-block");
    if (deleteBlockBtn) {
        deleteBlockBtn.addEventListener("click", async () => {
            const blockId = document.getElementById("block-id-value").value;
            if (!blockId) return;

            try {
                await deleteBlock(blockId);
                const el = document.querySelector(`.widget[data-id="${blockId}"]`);
                if (el) el.remove();
            } catch (e) {
                console.error("Ошибка при удалении блока:", e);
                showNotification("Ошибка при удалении блока: " + e.message);
            }
        });
    }

    // Сабмит формы
    const blockForm = document.getElementById("block-form");
    if (blockForm) {
        blockForm.addEventListener("submit", async function (e) {
            e.preventDefault();

            const blockType = blockForm.dataset.type;
            const blockId = document.getElementById("block-id-value").value;
            const fileInput = document.getElementById("block-image");
            const file = fileInput.files[0];

            if (!blockId && !file) {
                showNotification("Для нового блока необходимо загрузить изображение.");
                return;
            }

            // Проверка, начинается ли URL с http:// или https://
            const url = blockForm.querySelector('input[name="block_url"]').value.trim();
            if (url && !/^https?:\/\//i.test(url)) {
                showNotification("URL должен начинаться с http:// или https://");
                return;
            }

            // Логика отправки формы остается без изменений
            // const bgPos = imagePlaceholder.style.backgroundPosition.split(' ');
            // const bgX = bgPos[0] || '0px';
            // const bgY = bgPos[1] || '0px';
            // document.getElementById("bg-position-value").value = `${bgX} ${bgY}`;

            const bgPos = imagePlaceholder.style.backgroundPosition.split(' ');
            const bgX = bgPos[0] || '0px';
            const bgY = bgPos.length > 1 ? bgPos[1] : '0px';
            document.getElementById("bg-position-value").value = `${bgX} ${bgY}`;

            const formData = new FormData(blockForm);
            formData.append("block_type", blockType);
            formData.append("size", document.getElementById("block-size-value").value);
            formData.append("bg_position", document.getElementById("bg-position-value").value);
            formData.append("block_id", document.getElementById("block-id-value").value);
            formData.append("block_image", fileInput.files[0]);
            formData.append("block_url", blockForm.querySelector('input[name="block_url"]').value);
            const existing = blockForm.querySelector('input[name="existing_image"]')?.value;
            if (existing) formData.append("existing_image", existing);

            // const mxrValue = document.querySelector("input[name='mxr']")?.value;
            // if (mxrValue) formData.append("mxr", mxrValue);
            
            await saveBlock(formData);
        });
    }
});



function openModal(modal) {
    modal.classList.add("active");
    document.body.classList.add("modal-open");
}

function closeModal(modal) {
    if (!modal) return; 
    modal.classList.remove("active");
    setTimeout(() => {
        if (!document.querySelector(".modal-wrapper.active")) {
            document.body.classList.remove("modal-open");
            document.body.style.overflow = "auto";
        }
    }, 100);
}