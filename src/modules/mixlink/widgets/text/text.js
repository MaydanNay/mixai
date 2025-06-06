document.addEventListener("DOMContentLoaded", function () {
    // === Элементы превью ===
    const titleInput = document.getElementById("block-title");
    const descriptionInput = document.getElementById("block-description");
    const previewTitle = document.querySelector("#text-preview .text-title");
    const previewDescription = document.querySelector("#text-preview .text-description");
    const previewBlock = document.querySelector("#text-preview");
    const textInput = document.getElementById("text-input");
    const textPreview = document.getElementById("text-preview");

    // === Обновление заголовка и описания ===
    function updatePreview() {
        previewTitle.innerHTML = titleInput.value.trim() || "Придумай заголовок";
        previewDescription.innerHTML = (descriptionInput.value.trim() || "Содержание")
        .replace(/\n/g, "<br>")
        .replace(/ /g, "&nbsp;");
    }

    titleInput?.addEventListener("input", updatePreview);
    descriptionInput?.addEventListener("input", updatePreview);
    updatePreview();

    // === Обновление контента виджета "Текст" ===
    textInput?.addEventListener("input", () => {
        textPreview.innerHTML = textInput.value    
    });

    // === Кнопки смены размера ===
    const sizeButtons = document.querySelectorAll('.size-button');
    sizeButtons.forEach(button => {
        button.addEventListener('click', () => {
            sizeButtons.forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');

            const size = button.dataset.size;
            previewBlock.classList.remove('small', 'large');
            previewBlock.classList.add(size);
        });
    });
    previewBlock.classList.add('large'); // по умолчанию

    // === Выравнивание текста ===
    const textAlignButtons = document.querySelectorAll(".text-align");
    textAlignButtons.forEach(button => {
        button.addEventListener("click", () => {
            const align = button.dataset.align;
            textAlignButtons.forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');

            previewTitle.style.textAlign = align;
            previewDescription.style.textAlign = align;
            textPreview.style.textAlign = align;
        });
    });

    // === Модалки ===
    const widgets = document.querySelectorAll(".widget");
    widgets.forEach(widget => {
        widget.addEventListener("click", function () {
            const widgetType = this.getAttribute("data-type");

            document.querySelectorAll(".modal-wrapper").forEach(modal => {
                modal.classList.remove("active");
            });

            const modalToShow = document.getElementById(`modal-${widgetType}`);
            if (modalToShow) openModal(modalToShow);
        });
    });

    document.querySelectorAll(".close-modal-button").forEach(button => {
        button.addEventListener("click", function () {
            const modal = this.closest(".modal-wrapper");
            if (modal) closeModal(modal);
        });
    });

    document.querySelectorAll(".modal-wrapper").forEach(modal => {
        modal.addEventListener("click", function (event) {
            if (event.target === modal) closeModal(modal);
        });
        modal.classList.remove("active");
    });
});

// === Вспомогательные функции ===
function openModal(modal) {
    modal.classList.add("active");
    document.body.classList.add("modal-open");
}

function closeModal(modal) {
    modal.classList.remove("active");
    setTimeout(() => {
        if (document.querySelectorAll(".modal-wrapper.active").length === 0) {
            document.body.classList.remove("modal-open");
            document.body.style.overflow = "auto";
        }
    }, 100);
}

function toggleStyle(el, property, onValue, offValue) {
    el.style[property] = el.style[property] === onValue ? offValue : onValue;
}
