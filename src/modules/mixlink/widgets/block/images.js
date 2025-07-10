import { openModal, closeModal, registerModalCloseHandlers } from '/mixlink/widgets/block/modalUtils.js';
import { saveBlock, deleteBlock } from '/mixlink/widgets/block/siteManager.js';

document.addEventListener("DOMContentLoaded", () => {
    let controller = new AbortController();
    let isSaving = false;

    const saveButton = document.getElementById("save-image-button");
    const imageForm = document.getElementById("image-form");
    const imagePlaceholder = document.getElementById("image-placeholder");
    const placeholderImg = document.getElementById("placeholder-img");
    const changeImageBtn = imageForm.querySelector(".change-image-btn");
    const fileInput = document.getElementById("block-image");
    const sizeButtons = imageForm.querySelectorAll(".size-button");
    const hiddenSizeInput = document.getElementById("block-size-value");
    const bgPositionInput = document.getElementById("bg-position-value");
    const blockUrlInput = imageForm.querySelector('input[name="block_url"]');
    const existingImageInput = imageForm.querySelector('input[name="existing_image"]');
    const blockIdInput = document.getElementById("block-id-value");
    const deleteBlockBtn = document.getElementById("delete-image-block");
    const container = document.querySelector('.widget-container');
    const template = container.querySelector('.widget.template[data-type="image"]');
    const modal = document.getElementById('modal-image')

    // Функция для очистки / инициализации формы блока
    function resetBlockForm() {
        imageForm.reset();
        imagePlaceholder.style.backgroundImage = '';
        imagePlaceholder.style.backgroundSize = "cover";
        imagePlaceholder.style.backgroundPosition = '0px 0px';
        imagePlaceholder.classList.toggle("large", true);
        imagePlaceholder.classList.remove("small");
        sizeButtons.forEach(btn => btn.classList.toggle("active", btn.dataset.size === "large"));
        hiddenSizeInput.value = "large";
        placeholderImg.style.display = "block";
        changeImageBtn.style.display = "none";
        blockUrlInput.value = '';
        blockIdInput.value = '';
        deleteBlockBtn.style.display = "none";
        existingImageInput.value = '';
        controller = new AbortController();
    }

    // Закрытие модалки крестиком и кликом по фону
    // registerModalCloseHandlers(resetBlockForm, controller);
    registerModalCloseHandlers(modal, resetBlockForm, controller);

    // Открытие / закрытие модалок
    container.addEventListener("click", e => {
        const widget = e.target.closest('.widget[data-type="image"]');
        if (!widget) return;
        e.preventDefault();

        // Открываем модалку и заполняем её
        resetBlockForm();
        openModal(modal);

        const blockId = widget.dataset.id;
        if (!blockId) return;

        // Подгружаем существующий
        const imgUrl = widget.dataset.image;
        const pos = widget.dataset.bgPosition || "0px 0px";
        const url = widget.dataset.url || "";

        // Скрываем placeholder, показываем картинку
        imagePlaceholder.style.backgroundImage = `url(${imgUrl})`;
        imagePlaceholder.style.backgroundPosition = pos;
        placeholderImg.style.display = "none";
        changeImageBtn.style.display = "block";

        // // Всегда делаем large активным при открытии
        // hiddenSizeInput.value = "large";
        // hiddenSizeInput.value = widget.dataset.size;
        // sizeButtons.forEach(btn => btn.classList.toggle("active", btn.dataset.size === "large"));
        // imagePlaceholder.classList.add("large");
        // imagePlaceholder.classList.remove("small");

        const initialSize = widget.dataset.size || "large";
        hiddenSizeInput.value = initialSize;
        sizeButtons.forEach(btn => btn.classList.toggle("active", btn.dataset.size === initialSize));
        imagePlaceholder.classList.toggle("large", initialSize === "large");
        imagePlaceholder.classList.toggle("small", initialSize === "small");

        // Устанавливаем остальные поля
        bgPositionInput.value = pos;
        blockUrlInput.value = url;
        blockIdInput.value = blockId;
        existingImageInput.value = imgUrl;
        deleteBlockBtn.style.display = "block";
    });

    // Обработчики клика по кнопкам «Большой / Маленький»
    sizeButtons.forEach(button => {
        button.addEventListener("click", () => {
            sizeButtons.forEach(btn => btn.classList.remove("active"));
            button.classList.add("active");

            // Устанавливаем размер в placeholder
            const chosenSize = button.dataset.size;
            hiddenSizeInput.value = chosenSize;
            imagePlaceholder.classList.toggle("large", chosenSize === "large");
            imagePlaceholder.classList.toggle("small", chosenSize === "small");
        });
    });

    // Загрузка изображения
    imagePlaceholder.addEventListener("click", () => {
        if (!imagePlaceholder.style.backgroundImage) fileInput.click();
    });
    changeImageBtn.addEventListener("click", () => fileInput.click());

    // Обработчик изменения файла
    fileInput.addEventListener("change", () => {
        const file = fileInput.files[0];
        if (!file) return;

        // Проверка типа файла
        const reader = new FileReader();
        reader.onload = e => {
            const img = new Image();
            img.onload = () => {
                imagePlaceholder.dataset.naturalWidth = img.width;
                imagePlaceholder.dataset.naturalHeight = img.height;
                imagePlaceholder.style.backgroundImage = `url(${e.target.result})`;
                imagePlaceholder.style.backgroundSize = "cover";
                imagePlaceholder.style.backgroundPosition = "0px 0px";
                placeholderImg.style.display = "none";
                changeImageBtn.style.display = "block";
            };
            img.src = e.target.result;
        };
        reader.readAsDataURL(file);
    });

    // Перетаскивание изображения
    let isDragging = false, startX, startY, initX, initY;

    imagePlaceholder.addEventListener('mousedown', (e) => {
        if (!imagePlaceholder.style.backgroundImage) return;
        isDragging = true;
        startX = e.clientX;
        startY = e.clientY;

        [initX, initY] = imagePlaceholder.style.backgroundPosition
            .match(/(-?\d+)px\s+(-?\d+)px/)
            .slice(1).map(Number);

        const { clientWidth: cw, clientHeight: ch } = imagePlaceholder;
        const nw = +imagePlaceholder.dataset.naturalWidth;
        const nh = +imagePlaceholder.dataset.naturalHeight;
        if (nw && nh) {
            const scale = Math.max(cw / nw, ch / nh);
            imagePlaceholder.dataset.minX = cw - nw * scale;
            imagePlaceholder.dataset.minY = ch - nh * scale;
        }
    });

    document.addEventListener("mousemove", e => {
        if (!isDragging) return;
        let x = initX + (e.clientX - startX);
        let y = initY + (e.clientY - startY);
        const minX = +imagePlaceholder.dataset.minX || 0;
        const minY = +imagePlaceholder.dataset.minY || 0;
        imagePlaceholder.style.backgroundPosition =
            `${Math.max(minX, Math.min(0, x))}px ${Math.max(minY, Math.min(0, y))}px`;
    });
    document.addEventListener("mouseup", () => { isDragging = false; });

    // Сабмит формы
    imageForm.addEventListener("submit", async e => {
        e.preventDefault();
        if (isSaving) return;
        isSaving = true;
        saveButton.disabled = true;
        saveButton.classList.add("disabled");

        // Проверка наличия блока и изображения
        const blockId = blockIdInput.value;
        const file = fileInput.files[0];
        if (!blockId && !file) return showNotification("Для нового блока необходимо загрузить изображение.");

        // Проверка, начинается ли URL с http:// или https://
        const url = blockUrlInput.value.trim();
        if (url && !/^https?:\/\//i.test(url)) return showNotification("URL должен начинаться с http:// или https://");

        // Сохраняем позицию
        const [bgX, bgY] = imagePlaceholder.style.backgroundPosition.split(' ');
        bgPositionInput.value = `${bgX||'0px'} ${bgY||'0px'}`;

        // Собираем formData
        const formData = new FormData(imageForm);
        formData.append("block_type", imageForm.dataset.type);
        formData.append("size", hiddenSizeInput.value);
        formData.append("bg_position", bgPositionInput.value);
        formData.append("block_id", blockIdInput.value);
        formData.append("block_image", fileInput.files[0]);
        formData.append("block_url", blockUrlInput.value);

        if (file) formData.append("block_image", file);
        if (existingImageInput.value) formData.set("existing_image", existingImageInput.value);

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
        resetBlockForm();

        // Клонируем первый шаблонный .widget[type=image] для разметки
        let widgetEl = container.querySelector(`.widget[data-id="${block.id}"]`);
        if (!widgetEl) {
            widgetEl = template.cloneNode(true);
            widgetEl.classList.remove('template');
            widgetEl.style.display = '';

            // 1) Убираем placeholder‑иконку
            const placeholder = widgetEl.querySelector('.block-preview-img');
            if (placeholder) placeholder.remove();

            // 2) Вставляем в начало списка реальных блоков
            const firstReal = container.querySelector('.widget:not(.template)');
            if (firstReal) {
                container.insertBefore(widgetEl, firstReal);
            } else {
                container.prepend(widgetEl);
            }
        }

        // Обновляем data-атрибуты
        widgetEl.dataset.id = block.id;
        widgetEl.dataset.image = block.image;
        widgetEl.dataset.url = block.url;
        widgetEl.dataset.size = block.size;
        widgetEl.style.backgroundPosition = block.bg_position;

        // Обновляем шаблон заранее, чтобы позиция не «терялась»
        template.dataset.bgPosition = block.bg_position;

        // Стили
        widgetEl.style.setProperty('--bg-image', `url(${block.image})`);
        widgetEl.style.setProperty('--bg-position', block.bg_position);
        widgetEl.style.backgroundImage = `url(${block.image})`;
        widgetEl.style.backgroundPosition = block.bg_position;
        widgetEl.classList.toggle('large', block.size === 'large');
        widgetEl.classList.toggle('small', block.size === 'small');

        isSaving = false;
        saveButton.disabled = false;
        saveButton.classList.remove("disabled");
    });

    // Удаление блока
    deleteBlockBtn.addEventListener("click", async () => {
        const blockId = blockIdInput.value;
        if (!blockId) return;
        try {
            await deleteBlock(blockId, controller.signal);
            // const el = document.querySelector(`.widget[data-id="${blockId}"]`);
            // if (el) el.remove();
        } catch (err) {
            console.error("Ошибка при удалении блока:", err);
        }
    });
    resetBlockForm();
});