import { openModal, closeModal, registerModalCloseHandlers } from '/mixlink/widgets/block/modalUtils.js';
import { saveBlock, deleteBlock } from '/mixlink/widgets/block/siteManager.js';

document.addEventListener("DOMContentLoaded", function () {
    let controller = new AbortController();
    let isSaving = false;

    const saveButton = document.getElementById("save-text-button");
    const deleteBlockBtn = document.getElementById("delete-text-button");
    const textAlignButtons = document.querySelectorAll(".text-align");
    const textForm = document.getElementById("text-form");
    const titleInput = document.getElementById("block-title");
    const descriptionInput = document.getElementById("block-description");
    const previewTitle = document.querySelector("#text-preview .text-title");
    const previewDescription = document.querySelector("#text-preview .text-description");
    const previewBlock = document.querySelector("#text-preview");
    const widgets = document.querySelectorAll('.widget[data-type="text"]');
    const container = document.querySelector('.widget-container');
    const template = container.querySelector('.widget.template[data-type="text"]');

    const modal = document.getElementById("modal-text");

    const alignValue = document.getElementById("text-align-value");
    const sizeValue  = document.getElementById("text-size-value");

    // Устанавливаем выравнивание по левому краю по умолчанию при открытии
    function setLeftAlignDefault() {
        const leftAlignButton = document.querySelector('.text-align[data-align="left"]');
        if (leftAlignButton) {
            textAlignButtons.forEach(btn => btn.classList.remove('active'));
            leftAlignButton.classList.add('active');
            previewTitle.style.textAlign = "left";
            previewDescription.style.textAlign = "left";
            previewBlock.style.textAlign = "left";
        }
    }

    function resetTextForm() {
        // 1) Сброс полей
        textForm.reset();
        document.getElementById("block-id").value = "";
        titleInput.value = "";
        descriptionInput.value = "";
        alignValue.value = 'left';
        sizeValue.value  = 'large';

        // 2) Сброс превью
        updatePreview();
        previewBlock.classList.remove("small","large");
        previewBlock.classList.add("large");
        setLeftAlignDefault();

        // 3) Скрыть кнопку удаления
        deleteBlockBtn.style.display = "none";

        // 4) Обновить контроллер для новых запросов
        controller = new AbortController();
    }


    // Закрытие модалки крестиком и кликом по фону
    registerModalCloseHandlers(modal, resetTextForm, controller);

    function updatePreview() {
        previewTitle.textContent = titleInput.value.trim() || "Придумай заголовок";
        previewDescription.textContent = descriptionInput.value.trim() || "Содержание"
    }

    titleInput?.addEventListener("input", updatePreview);
    descriptionInput?.addEventListener("input", updatePreview);
    updatePreview();

    // === Обновление контента виджета "Текст" ===
    // const previewBlock = document.getElementById("text-input");
    // previewBlock?.addEventListener("input", () => {
    //     previewBlock.innerHTML = textInput.value    
    // });

    // === Кнопки смены размера ===
    const sizeButtons = document.querySelectorAll('.size-button');
    sizeButtons.forEach(button => {
        button.addEventListener('click', () => {
            sizeValue.value = button.dataset.size;
            sizeButtons.forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');

            const size = button.dataset.size;
            previewBlock.classList.remove('small', 'large');
            previewBlock.classList.add(size);
        });
    });
    previewBlock.classList.add('large');

    // === Выравнивание текста ===
    textAlignButtons.forEach(button => {
        button.addEventListener("click", () => {
            const align = button.dataset.align;
            alignValue.value = align
            textAlignButtons.forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');

            previewTitle.style.textAlign = align;
            previewDescription.style.textAlign = align;
        });
    });

    // Сохранение текстового блока
    textForm.addEventListener("submit", async function(e) {
        e.preventDefault();
        if (isSaving) return;
        isSaving = true;
        saveButton.disabled = true;

        // Проверяем заполненность полей
        const title = titleInput.value.trim();
        if (title.length > 100) {
            showNotification("Заголовок не должен превышать 100 символов");
            isSaving = false;
            saveButton.disabled = false;
            return;
        }

        const description = descriptionInput.value.trim();
        if (description.length > 1000) {
            showNotification("Описание не должно превышать 1000 символов");
            isSaving = false;
            saveButton.disabled = false;
            return;
        }

        if (title === "" && description === "") {
            showNotification("Заполните хотя бы заголовок или описание");
            isSaving = false;
            saveButton.disabled = false;
            return;
        }

        const align = document.querySelector(".text-align.active")?.dataset.align || "left";
        const size = document.querySelector(".size-button.active")?.dataset.size || "large";
        const blockId = document.getElementById("block-id").value;

        const formData = new FormData(textForm);
        formData.append("block_type", textForm.dataset.type);
        formData.append("title", title);
        formData.append("description", description);
        formData.append("align", align);
        formData.append("size", size);
        formData.append("block_id", blockId);

        let block;
        try {
            block = await saveBlock(formData, controller.signal);
        } catch (err) {
            console.error("Ошибка при сохранении блока:", err);
            isSaving = false;
            saveButton.disabled = false;

            return;
        }
        resetTextForm();

        let widgetEl = container.querySelector(`.widget[data-id="${block.id}"]`);
        if (!widgetEl) {
            widgetEl = template.cloneNode(true);
            widgetEl.classList.remove('template');
            container.prepend(widgetEl);
        }

        // общие обновления для нового и существующего
        widgetEl.dataset.id = block.id;
        widgetEl.dataset.title = block.title;
        widgetEl.dataset.description = block.description;
        widgetEl.dataset.align = block.align;
        widgetEl.dataset.size = block.size;

        // Обновляем data-атрибуты
        widgetEl.querySelector('.text-title-public').textContent = block.title;
        widgetEl.querySelector('.text-description-public').textContent = block.description;
        
        // переключаем классы размера и выравнивания
        widgetEl.classList.toggle('small', block.size === 'small');
        widgetEl.classList.toggle('large', block.size === 'large');
        widgetEl.style.textAlign = block.align;

        // В конце сбрасываем кнопку и флаг
        saveButton.disabled = false;
        isSaving = false;
    });

    // Удаление блока
    if (deleteBlockBtn) {
        deleteBlockBtn.addEventListener("click", async () => {
            const blockId = document.getElementById("block-id").value;
            if (!blockId) return;
            try {
                await deleteBlock(blockId, controller.signal);
                // const el = document.querySelector(`.widget[data-id="${blockId}"]`);
                // if (el) el.remove();
            } catch (e) {
                console.error("Ошибка при удалении блока:", e);
            }
        });
    }

    // === Модалки ===
    widgets.forEach(widget => {
        widget.addEventListener("click", () => {
            const widgetType = widget.dataset.type;
            const blockId = widget.dataset.id;

            document.querySelectorAll(".modal-wrapper.active").forEach(modal => closeModal(modal));

            const modalToShow = document.getElementById(`modal-${widgetType}`);
            if (modalToShow) {
                openModal(modalToShow);

                if (blockId) {
                    // 1) проставляем id
                    document.getElementById("block-id").value = blockId;

                    // 2) заполняем текст из data-атрибутов
                    titleInput.value = widget.dataset.title || "";
                    descriptionInput.value = widget.dataset.description || "";

                    // 3) проставляем выравнивание
                    const align = widget.dataset.align || "left";
                    textAlignButtons.forEach(btn => btn.classList.remove("active"));
                    const alignBtn = document.querySelector(`.text-align[data-align="${align}"]`);
                    if (alignBtn) alignBtn.classList.add("active");
                    previewTitle.style.textAlign = align;
                    previewDescription.style.textAlign = align;
                    previewBlock.style.textAlign = align;

                    // 4) проставляем размер
                    const size = widget.dataset.size || "large";
                    sizeButtons.forEach(btn => btn.classList.remove("active"));
                    const sizeBtn = document.querySelector(`.size-button[data-size="${size}"]`);
                    if (sizeBtn) sizeBtn.classList.add("active");
                    previewBlock.classList.remove("small","large");
                    previewBlock.classList.add(size);

                    // 5) обновляем превью и показываем кнопку удаления
                    updatePreview();
                    deleteBlockBtn.style.display = "block";
                } else {
                    setLeftAlignDefault();
                    document.getElementById("block-id").value = "";
                    titleInput.value = "";
                    descriptionInput.value = "";
                    updatePreview();
                    deleteBlockBtn.style.display = "none";
                    alignValue.value = 'left';
                    sizeValue.value  = 'large';

                    // Сброс размера в UI
                    sizeButtons.forEach(btn => btn.classList.remove('active'));
                    const largeBtn = document.querySelector('.size-button[data-size="large"]');
                    largeBtn.classList.add('active');

                    // Сброс превью-класса
                    previewBlock.classList.remove('small','large');
                    previewBlock.classList.add('large');

                }
            }
        });
    });
    // Инициализация выравнивания по левому краю при загрузке
    // setLeftAlignDefault();
    resetTextForm();
});

// function toggleStyle(el, property, onValue, offValue) {
//     el.style[property] = el.style[property] === onValue ? offValue : onValue;
// }