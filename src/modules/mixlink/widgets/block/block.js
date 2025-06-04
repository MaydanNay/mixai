document.addEventListener("DOMContentLoaded", function () {
    // Открытие/закрытие модалок
    const widgets = document.querySelectorAll(".widget");
    widgets.forEach(widget => {
        widget.addEventListener("click", function() {
            const widgetType = this.getAttribute("data-type");
            document.querySelectorAll(".modal-wrapper").forEach(modal => {
                modal.classList.remove("active");
            });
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
        modal.classList.remove("active");
    });

    // Выбор размера (Большой / Маленький)
    const sizeButtons = document.querySelectorAll(".size-button");
    const imagePlaceholder = document.getElementById("image-placeholder");
    const hiddenSizeInput = document.getElementById("block-size-value");
    imagePlaceholder.classList.add("large");
    hiddenSizeInput.value = "large";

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

    // Preview загруженного файла
    const fileInput = document.getElementById("block-image");
    const placeholderImg = document.getElementById("placeholder-img");
    const imageLabel = document.getElementById("image-label");
    const changeCoverBtn = document.getElementById("change-cover-btn");
    let imgWidth, imgHeight;

    fileInput.addEventListener("change", () => {
        const file = fileInput.files[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = e => {
            imagePlaceholder.style.backgroundImage = `url(${e.target.result})`;
            imagePlaceholder.style.backgroundSize = "cover";
            imagePlaceholder.style.backgroundPosition = "center";
            placeholderImg.style.display = "none";

            // Скрываем label и показываем кнопку "Изменить обложку"
            imageLabel.style.display = "none";
            changeCoverBtn.style.display = "block";

            // Получаем размеры изображения
            const img = new Image();
            img.src = e.target.result;
            img.onload = () => {
                imgWidth = img.width;
                imgHeight = img.height;
            };
        };
        reader.readAsDataURL(file);
    });

    // Обработчик кнопки "Изменить обложку"
    changeCoverBtn.addEventListener("click", () => {
        fileInput.click();
    });

    // Сабмит формы блока
    const blockForm = document.getElementById("block-form");
    if (blockForm) {
        blockForm.addEventListener("submit", async function (e) {
            e.preventDefault();
            const formData = new FormData(blockForm);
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
                const result = await response.json();
                window.location.href = result.url;
            } catch (error) {
                console.error(error);
                alert("Не удалось сохранить блок, попробуйте позже.");
            }
        });
    }

    // Перетаскивание изображения
    let isDragging = false;
    let startX, startY, initialX, initialY;
    const hiddenBgPositionInput = document.getElementById("bg-position-value");

    function startDrag(e) {
        if (!imagePlaceholder.style.backgroundImage) return;
        isDragging = true;
        startX = e.clientX || e.touches[0].clientX;
        startY = e.clientY || e.touches[0].clientY;
        const bgPos = imagePlaceholder.style.backgroundPosition.split(' ');
        initialX = parseInt(bgPos[0]) || 0;
        initialY = parseInt(bgPos[1]) || 0;
        imagePlaceholder.classList.add('dragging');
    }

    function drag(e) {
        if (!isDragging) return;
        const clientX = e.clientX || e.touches[0].clientX;
        const clientY = e.clientY || e.touches[0].clientY;
        const dx = clientX - startX;
        const dy = clientY - startY;

        // Динамические ограничения
        const containerWidth = imagePlaceholder.offsetWidth;
        const containerHeight = imagePlaceholder.offsetHeight;
        const maxX = Math.max(0, imgWidth - containerWidth); // Ограничиваем, если изображение больше
        const maxY = Math.max(0, imgHeight - containerHeight);

        // Ограничиваем позицию
        const newX = Math.min(Math.max(initialX + dx, -maxX), 0);
        const newY = Math.min(Math.max(initialY + dy, -maxY), 0);

        imagePlaceholder.style.backgroundPosition = `${newX}px ${newY}px`;
        hiddenBgPositionInput.value = `${newX}px ${newY}px`;
    }

    function stopDrag() {
        isDragging = false;
        imagePlaceholder.classList.remove('dragging');
    }

    // Мышь
    imagePlaceholder.addEventListener('mousedown', startDrag);
    document.addEventListener('mousemove', drag);
    document.addEventListener('mouseup', stopDrag);

    // Сенсорные устройства
    imagePlaceholder.addEventListener('touchstart', startDrag);
    document.addEventListener('touchmove', drag);
    document.addEventListener('touchend', stopDrag);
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