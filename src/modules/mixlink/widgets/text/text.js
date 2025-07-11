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
    const textAlignButtons = document.querySelectorAll(".text-align");
    const sizeButtons = document.querySelectorAll('.size-button');
    const textForm = document.getElementById("text-form");
    const widgets = document.querySelectorAll('.widget[data-type="text"]');
    const container = document.querySelector('.widget-container');
    const template = container.querySelector('.widget.template[data-type="text"]');
    const modal = document.getElementById("modal-text");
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
        // Сброс полей
        textForm.reset();
        blockIdField.value = "";
        titleInput.value = "";
        descriptionInput.value = "";
        alignValue.value = 'left';
        sizeValue.value  = 'large';

        // Сброс превью
        updatePreview();
        previewBlock.classList.remove("small","large");
        previewBlock.classList.add("large");
        setLeftAlignDefault();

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
        updatePreview();

        // Показать кнопку удаления
        deleteBlockBtn.style.display = 'block';
    }

    // Открытие модального окна
    widgets.forEach(widget => {
        widget.addEventListener("click", () => {
            const opened = document.querySelector(".modal-wrapper.active");
            if (opened) closeModal(opened);

            if (widget.dataset.id) {
                populateTextForm(widget);
            } else {
                resetTextForm();
            }
            openModal(modal);
        });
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

    // /**
    //  * Собирает текущий порядок блоков и записывает его в скрытое поле формы
    //  */
    // function updateBlocksOrder() {
    // const order = Array
    //     .from(container.querySelectorAll('.widget[data-id]'))
    //     .map(w => w.dataset.id);
    // document.getElementById('blocks-order-field').value = order.join(',');
    // }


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

        // const align = document.querySelector(".text-align.active")?.dataset.align || "left";
        // const size = document.querySelector(".size-button.active")?.dataset.size || "large";
        // const blockId = document.getElementById("block-id").value;

        const formData = new FormData(textForm);
        formData.append("block_type", textForm.dataset.type);
        // formData.append("title", title);
        // formData.append("description", description);
        // formData.append("align", align);
        // formData.append("size", size);
        // formData.append("block_id", blockId);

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

            // 1) делаем видимым и публичным превью
            widgetEl.style.display = "";
            widgetEl.classList.add('text-preview-public');

            // Навешиваем click точно так же, как при инициализации
            widgetEl.addEventListener('click', () => {
                const opened = document.querySelector(".modal-wrapper.active");
                if (opened) closeModal(opened)
                populateTextForm(widgetEl);
                openModal(modal);
            });
            container.prepend(widgetEl);

            // Добавляем класс анимации
            widgetEl.classList.add('new-block');

            // Через 400 мс (длительность анимации) убираем вспомогательный класс
            setTimeout(() => {
                widgetEl.classList.remove('new-block');
            }, 400);

            // Плавный скролл к вновь созданному блоку
            setTimeout(() => {
                widgetEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }, 420);

            // 3) Обновляем порядок блоков
            // updateBlocksOrder();
        }

        // общие обновления для нового и существующего
        widgetEl.dataset.id = block.id;
        widgetEl.dataset.title = block.title;
        widgetEl.dataset.description = block.description;
        widgetEl.dataset.align = block.align;
        widgetEl.dataset.size = block.size;

        // 3) Всегда сбрасываем старые классы и проставляем актуальные
        widgetEl.classList.remove('align-left','align-center','align-right','small','large');
        widgetEl.classList.add(`align-${block.align}`, block.size);

        // переключаем классы размера и выравнивания
        widgetEl.classList.toggle('small', block.size === 'small');
        widgetEl.classList.toggle('large', block.size === 'large');
        widgetEl.classList.toggle(`align-${block.align}`, true);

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