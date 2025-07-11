import { openModal, closeModal, registerModalCloseHandlers } from '/mixlink/widgets/block/modalUtils.js';
import { saveBlock, deleteBlock } from '/mixlink/widgets/block/siteManager.js';

document.addEventListener("DOMContentLoaded", function () {
    const saveButton = document.getElementById("save-text-button");
    const deleteBlockBtn = document.getElementById("delete-text-button");
    const blockIdField = document.getElementById("block-id");
    const titleInput = document.getElementById("block-title");
    const descriptionInput = document.getElementById("block-description");
    const previewTitle = document.querySelector("#text-preview .text-title");
    const previewDescription = document.querySelector("#text-preview .text-description");
    const previewBlock = document.querySelector("#text-preview");
    const textForm = document.getElementById("text-form");
    const container = document.querySelector('.widget-container');
    const template = container.querySelector('.widget.template[data-type="text"]');
    const modal = document.getElementById("modal-text");
    const sizeButtons = modal.querySelectorAll('.size-button');
    const textAlignButtons = modal.querySelectorAll(".text-align");
    const leftAlignButton = modal.querySelector('.text-align[data-align="left"]');
    const alignValue = document.getElementById("text-align-value");
    const sizeValue  = document.getElementById("text-size-value");

    let controller = new AbortController();
    let isSaving = false;

    // Обновление превью при вводе текста
    function updatePreview() {
        previewTitle.textContent = titleInput.value.trim() || "Придумай заголовок";
        previewDescription.textContent = descriptionInput.value.trim() || "Содержание"
    }

    // Устанавливаем выравнивание по левому краю по умолчанию при открытии
    function setLeftAlignDefault() {
        if (leftAlignButton) {
            textAlignButtons.forEach(btn => btn.classList.remove('active'));
            leftAlignButton.classList.add('active');
            previewTitle.style.textAlign = "left";
            previewDescription.style.textAlign = "left";
            previewBlock.style.textAlign = "left";
        }
    }

    function resetTextForm() {
        textForm.reset();
        blockIdField.value = "";
        titleInput.value = "";
        descriptionInput.value = "";
        alignValue.value = 'left';
        sizeValue.value  = 'large';

        // Сброс превью
        updatePreview();
        previewBlock.classList.remove("small", "large");
        previewBlock.classList.add("large");
        setLeftAlignDefault();

        // Сброс состояния кнопок размера
        const modalSizeBtns = modal.querySelectorAll('.size-button');
        modalSizeBtns.forEach(btn => btn.classList.remove('active'));
        const largeBtn = modal.querySelector('.size-button[data-size="large"]');
        if (largeBtn) largeBtn.classList.add('active');

        // Скрыть кнопку удаления
        deleteBlockBtn.style.display = "none";

        // Обновить контроллер для новых запросов
        controller = new AbortController();
    }

    // Новая функция для заполнения формы при редактировании
    function populateTextForm(widget) {
        const id = widget.dataset.id;
        const title = widget.dataset.title;
        const desc = widget.dataset.description;
        const align = widget.dataset.align  || 'left';
        const size = widget.dataset.size   || 'large';

        // Заполняем поля формы
        blockIdField.value = id;
        titleInput.value = title;
        descriptionInput.value = desc;
        alignValue.value = align;
        sizeValue.value = size;

        // Визуально выбрать кнопки
        textAlignButtons.forEach(btn => btn.classList.toggle('active', btn.dataset.align === align));
        sizeButtons.forEach(btn => btn.classList.toggle('active', btn.dataset.size  === size));

        // Обновить превью
        previewBlock.style.textAlign = align;
        previewBlock.classList.remove('small','large');
        previewBlock.classList.add(size);
        previewTitle.style.textAlign = align;
        previewDescription.style.textAlign = align;
        updatePreview();

        // Показать кнопку удаления
        deleteBlockBtn.style.display = 'block';
    }

    // Единый обработчик для всех текстовых виджетов (старых и вновь добавленных)
    container.addEventListener('click', (e) => {
        const widget = e.target.closest('.widget[data-type="text"]');
        if (!widget) return;
        const opened = document.querySelector('.modal-wrapper.active');
        if (opened) closeModal(opened);

        if (widget.dataset.id) {
            populateTextForm(widget);
        } else {
            resetTextForm();
        }
        openModal(modal);
    });

    // Закрытие модалки крестиком и кликом по фону
    registerModalCloseHandlers(modal, resetTextForm, controller);

    titleInput?.addEventListener("input", updatePreview);
    descriptionInput?.addEventListener("input", updatePreview);
    updatePreview();

    // Кнопки смены размера
    sizeButtons.forEach(button => {
        button.addEventListener('click', () => {
            const size = button.dataset.size;
            sizeValue.value = size
            sizeButtons.forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');
            previewBlock.classList.remove('small', 'large');
            previewBlock.classList.add(size);
        });
    });
    previewBlock.classList.add('large');

    // Выравнивание текста
    textAlignButtons.forEach(button => {
        button.addEventListener("click", () => {
            const align = button.dataset.align;
            alignValue.value = align
            textAlignButtons.forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');
            previewTitle.style.textAlign = align;
            previewDescription.style.textAlign = align;
            previewBlock.style.textAlign = align;
        });
    });

    // Сохранение текстового блока
    textForm.addEventListener("submit", async function(e) {
        e.preventDefault();
        if (isSaving) return;
        isSaving = true;
        saveButton.disabled = true;
        saveButton.classList.add("disabled");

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

        const formData = new FormData(textForm);
        formData.append("block_type", textForm.dataset.type);

        // ─── ЛОГИРУЕМ ПЕЙЛОАД ───
        for (let [key, val] of formData.entries()) {
            console.log('[TEXT block] ', key, val);
        }

        let block;
        try {
            block = await saveBlock(formData, controller.signal);
        } catch (err) {
            console.error("Ошибка при сохранении блока:", err);
            isSaving = false;
            saveButton.disabled = false;
            saveButton.classList.remove("disabled");
            return;
        }
        closeModal(modal);
        resetTextForm();

        let widgetEl = container.querySelector(`.widget[data-id="${block.id}"]`);
        if (!widgetEl) {
            widgetEl = template.cloneNode(true);
            widgetEl.classList.remove('template');
            widgetEl.style.display = "";
            widgetEl.classList.add('text-preview-public');
            widgetEl.classList.add(`align-${block.align}`, block.size);
            const divider = container.querySelector('.content-divider');
            container.insertBefore(widgetEl, divider);
        } else {
            widgetEl.classList.remove('align-left','align-center','align-right','small','large');
            widgetEl.classList.add(`align-${block.align}`, block.size);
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
        
        // В конце сбрасываем кнопку и флаг
        saveButton.disabled = false;
        saveButton.classList.remove("disabled");
        isSaving = false;
    });

    // Удаление блока
    if (deleteBlockBtn) {
        deleteBlockBtn.addEventListener("click", async () => {
            const blockId = document.getElementById("block-id").value;
            if (!blockId) return;
            try {
                await deleteBlock(blockId, controller.signal);
            } catch (e) {
                console.error("Ошибка при удалении блока:", e);
            }
        });
    }
    resetTextForm();
});