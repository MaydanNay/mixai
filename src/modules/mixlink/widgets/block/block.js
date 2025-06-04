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

    document.querySelectorAll(".close-modal-button").forEach(button => {
        button.addEventListener("click", () => {
            const modal = button.closest(".modal-wrapper");
            if (modal) closeModal(modal);
        });
    });

    document.querySelectorAll(".modal-wrapper").forEach(modal => {
        modal.addEventListener("click", event => {
            if (event.target === modal) closeModal(modal);
        });
        modal.classList.remove("active");
    });

    // Выбор размера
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

    // Сабмит формы
    const blockForm = document.getElementById("block-form");
    if (blockForm) {
        blockForm.addEventListener("submit", async function (e) {
            e.preventDefault();
            const bgPos = imagePlaceholder.style.backgroundPosition.split(' ');
            const bgX = bgPos[0] || '0px';
            const bgY = bgPos[1] || '0px';
            document.getElementById("bg-position-value").value = `${bgX} ${bgY}`;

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