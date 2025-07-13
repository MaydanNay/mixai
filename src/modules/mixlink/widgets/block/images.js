import { openModal, closeModal, registerModalCloseHandlers } from '/mixlink/widgets/block/modalUtils.js';
import { saveBlock, deleteBlock } from '/mixlink/widgets/block/siteManager.js';
import { makeBackgroundDraggable } from '/mixlink/basic/js/dragUtils.js';

document.addEventListener("DOMContentLoaded", () => {
    const saveButton = document.getElementById("save-image-button");
    const deleteBlockBtn = document.getElementById("delete-image-button");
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
    const container = document.querySelector('.widget-container');
    const template = container.querySelector('.widget.template[data-type="image"]');
    const modal = document.getElementById('modal-image')
    const blockLinkWrapper = imageForm.querySelector('.block-link-wrapper');
    const blockLinkInput = blockLinkWrapper.querySelector('.block-link');
    const blockLinkIcon = blockLinkWrapper.querySelector('.block-link-icon');

    let controller = new AbortController();
    let isSaving = false;

    // Включаем draggable‑лидер для блока изображения:
    makeBackgroundDraggable(imagePlaceholder, bgPositionInput);

    // Возвращает путь к иконке, исходя из содержимого URL
    function getPlatformIcon(url) {
        const platforms = {
            youtube: '/mixlink/widgets/images/youtube.png',
            pinterest: '/mixlink/widgets/images/pinterest.png',
            // x: '/mixlink/widgets/images/x.png',
            instagram: '/mixlink/widgets/images/instagram.png',
            default: '/mixlink/widgets/images/link.png',
            whatsapp: '/mixlink/widgets/images/whatsapp.png',
            telegram: '/mixlink/widgets/images/telegram.png',
            artstation: '/mixlink/widgets/images/artstation.png',
            behance: '/mixlink/widgets/images/behance.png',
            facebook: '/mixlink/widgets/images/facebook.png',
            spotify: '/mixlink/widgets/images/spotify.png',
            tiktok: '/mixlink/widgets/images/tiktok.png'
        };
        for (const key in platforms) {
            if (url.includes(key)) return platforms[key];
        }
        return platforms.default;
    }

    blockLinkInput.addEventListener('input', () => {
        const url = blockLinkInput.value.trim();
        if (!/^https?:\/\//i.test(url)) {
            blockLinkIcon.classList.add('hidden');
            blockLinkIcon.removeAttribute('src');
            return;
        }

        // Подставляем иконку
        blockLinkIcon.src = getPlatformIcon(url);
        blockLinkIcon.classList.remove('hidden');
    });

    // В самом верху, после констант:
    function recalcBounds() {
        // Получаем текущую позицию, либо из inline‑стиля, либо из computed‑стиля
        const bgPos = imagePlaceholder.style.backgroundPosition || getComputedStyle(imagePlaceholder).backgroundPosition;
        const match = bgPos.match(/(-?\d+)px\s+(-?\d+)px/);
        if (!match) return;

        const cw = imagePlaceholder.clientWidth;
        const ch = imagePlaceholder.clientHeight;
        const nw = +imagePlaceholder.dataset.naturalWidth;
        const nh = +imagePlaceholder.dataset.naturalHeight;
        if (!nw || !nh) return;
        const scale = Math.max(cw / nw, ch / nh);
        imagePlaceholder.dataset.minX = cw - nw * scale;
        imagePlaceholder.dataset.minY = ch - nh * scale;

        // Опционально: скорректировать текущую позицию, если она вышла за границы
        const [x0, y0] = match.slice(1).map(Number);

        const x1 = Math.max(+imagePlaceholder.dataset.minX, Math.min(0, x0));
        const y1 = Math.max(+imagePlaceholder.dataset.minY, Math.min(0, y0));
        imagePlaceholder.style.backgroundPosition = `${x1}px ${y1}px`;
    }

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
        blockLinkIcon.classList.add('hidden');
        blockLinkIcon.removeAttribute('src');
        controller = new AbortController();
    }

    function populateImageForm(widget) {
        const id = widget.dataset.id;
        const img = widget.dataset.image;
        const url = widget.dataset.url;
        const size = widget.dataset.size || 'large';
        const pos = widget.dataset.bgPosition || '0px 0px';

        blockIdInput.value = id;
        existingImageInput.value = img;
        hiddenSizeInput.value = size;
        bgPositionInput.value = pos;
        blockUrlInput.value = url;
        if (/^https?:\/\//i.test(url)) {
            blockLinkIcon.src = getPlatformIcon(url);
            blockLinkIcon.classList.remove('hidden');
        } else {
            blockLinkIcon.classList.add('hidden');
            blockLinkIcon.removeAttribute('src');
        }

        // визуально
        sizeButtons.forEach(btn => btn.classList.toggle('active', btn.dataset.size === size));
        imagePlaceholder.classList.toggle('large', size === 'large');
        imagePlaceholder.classList.toggle('small', size === 'small');
        imagePlaceholder.style.backgroundImage  = `url(${img})`;
        imagePlaceholder.style.backgroundPosition = pos;
        placeholderImg.style.display = 'none';
        changeImageBtn.style.display = 'block';
        deleteBlockBtn.style.display = 'block';

        // Показываем лоадер
        LoadingOverlay.show(modal);

        // 1) Загружаем реальный размер картинки
        const tmp = new Image();
        tmp.onload = () => {
            const cw = imagePlaceholder.clientWidth;
            const ch = imagePlaceholder.clientHeight;
            const scale = Math.max(cw / tmp.width, ch / tmp.height);
            imagePlaceholder.dataset.minX = cw - tmp.width * scale;
            imagePlaceholder.dataset.minY = ch - tmp.height * scale;
            imagePlaceholder.dataset.naturalWidth = tmp.width;
            imagePlaceholder.dataset.naturalHeight = tmp.height;
            recalcBounds();

            // Скрываем лоадер
            LoadingOverlay.hide(modal);

            openModal(modal);
        };
        tmp.src = img;
    }

    // Открытие модального окна
    container.addEventListener('click', (e) => {
        const widget = e.target.closest('.widget[data-type="image"]');
        if (!widget) return;
        const opened = document.querySelector(".modal-wrapper.active");
        if (opened) closeModal(opened);

        if (widget.dataset.id) {
            populateImageForm(widget);
        } else {
            resetBlockForm();
            openModal(modal);
        }
    });

    // Закрытие модалки крестиком и кликом по фону
    registerModalCloseHandlers(modal, resetBlockForm, controller);

    // Обработчики клика по кнопкам «Большой / Маленький»
    sizeButtons.forEach(button => {
        button.addEventListener("click", () => {
            sizeButtons.forEach(btn => btn.classList.remove("active"));
            button.classList.add("active");

            // Синхронизируем старые границы и позицию
            recalcBounds();
            const cw_old = imagePlaceholder.clientWidth;
            const ch_old = imagePlaceholder.clientHeight;
            const nw = +imagePlaceholder.dataset.naturalWidth;
            const nh = +imagePlaceholder.dataset.naturalHeight;
            const oldScaleX = (cw_old - +imagePlaceholder.dataset.minX) / nw;
            const oldScaleY = (ch_old - +imagePlaceholder.dataset.minY) / nh;
            const [x_old, y_old] = imagePlaceholder.style.backgroundPosition.match(/-?\d+/g).map(Number);

            // 2) переключаем класс, меняется размер контейнера
            const chosenSize = button.dataset.size;
            hiddenSizeInput.value = chosenSize;
            imagePlaceholder.classList.toggle("large", chosenSize === "large");
            imagePlaceholder.classList.toggle("small", chosenSize === "small");

            // Пересчитываем границы
            recalcBounds(); 
            const cw_new = imagePlaceholder.clientWidth;
            const ch_new = imagePlaceholder.clientHeight;
            const newScaleX = (cw_new - +imagePlaceholder.dataset.minX) / nw;
            const newScaleY = (ch_new - +imagePlaceholder.dataset.minY) / nh;

            // 4) вычисляем пропорциональную позицию
            const x_new = Math.round(x_old * newScaleX / oldScaleX);
            const y_new = Math.round(y_old * newScaleY / oldScaleY);
            imagePlaceholder.style.backgroundPosition = `${x_new}px ${y_new}px`;

            // 5) окончательно «прижимаем» к границам и сохраняем
            recalcBounds();
            bgPositionInput.value = imagePlaceholder.style.backgroundPosition;
        });
    });

    // Загрузка изображения
    imagePlaceholder.addEventListener("click", () => {
        if (!imagePlaceholder.style.backgroundImage) fileInput.click();
    });

    // Чтобы ни pointerdown, ни pointermove и т.д. не доходили до контейнера
    changeImageBtn.addEventListener('pointerdown', e => e.stopPropagation());
    changeImageBtn.addEventListener('pointermove', e => e.stopPropagation());
    changeImageBtn.addEventListener('pointerup', e => e.stopPropagation());

    changeImageBtn.addEventListener("click", e => {
        e.stopPropagation();
        fileInput.click();
    });

    // Обработчик изменения файла
    fileInput.addEventListener("change", () => {
        const file = fileInput.files[0];
        if (!file) return;

        // Показываем спиннер
        LoadingOverlay.show(modal);

        // Проверка типа файла
        const reader = new FileReader();
        reader.onload = e => {
            const img = new Image();
            img.onload = () => {
                // Убираем спиннер
                LoadingOverlay.hide(modal);

                imagePlaceholder.dataset.naturalWidth = img.width;
                imagePlaceholder.dataset.naturalHeight = img.height;
                imagePlaceholder.style.backgroundImage = `url(${e.target.result})`;
                imagePlaceholder.style.backgroundSize = "cover";
                imagePlaceholder.style.backgroundPosition = "0px 0px";
                recalcBounds();
                placeholderImg.style.display = "none";
                changeImageBtn.style.display = "block";
            };
            img.src = e.target.result;
        };
        
        // если что‑то пошло не так при чтении файла
        reader.onerror = () => {
            LoadingOverlay.hide(modal);
            showNotification("Не удалось загрузить изображение. Попробуйте ещё раз.");
        };

        reader.readAsDataURL(file);
    });

    // Сабмит формы
    imageForm.addEventListener("submit", async e => {
        e.preventDefault();
        if (isSaving) return;
        // isSaving = true;
        // saveButton.disabled = true;
        // saveButton.classList.add("disabled");

        // Проверка наличия блока и изображения
        const blockId = blockIdInput.value;
        const file = fileInput.files[0];
        if (!blockId && !file) {
            showNotification("Для нового блока необходимо загрузить изображение.");
            // isSaving = false;
            // saveButton.disabled = false;
            // saveButton.classList.remove("disabled");
            return;
        }

        // Проверка, начинается ли URL с http:// или https://
        const url = blockUrlInput.value.trim();
        if (url && !/^https?:\/\//i.test(url)) {
            showNotification("URL должен начинаться с http:// или https://");
            // isSaving = false;
            // saveButton.disabled = false;
            // saveButton.classList.remove("disabled");
            return;
        }

        isSaving = true;
        saveButton.disabled = true;
        saveButton.classList.add("disabled");

        // Сохраняем позицию
        const [bgX, bgY] = imagePlaceholder.style.backgroundPosition.split(' ');
        bgPositionInput.value = `${bgX||'0px'} ${bgY||'0px'}`;

        // Собираем formData
        const formData = new FormData(imageForm);
        formData.append("block_type", imageForm.dataset.type);
        
        // ─── ЛОГИРУЕМ ПЕЙЛОАД ───
        for (let [key, val] of formData.entries()) { console.log('[IMAGE block]', key, val); }
        
        let block;
        try {
            block = await saveBlock(modal, formData, controller.signal);
            resetBlockForm();

            // Клонируем первый шаблонный .widget[type=image] для разметки
            let widgetEl = container.querySelector(`.widget[data-id="${block.id}"]`);
            if (!widgetEl) {
                widgetEl = template.cloneNode(true);
                widgetEl.classList.remove('template');
                widgetEl.style.display = '';
                const placeholder = widgetEl.querySelector('.block-preview-img');
                if (placeholder) placeholder.remove();
                const divider = container.querySelector('.content-divider');
                container.insertBefore(widgetEl, divider);
            }

            // Обновляем data-атрибуты
            widgetEl.dataset.id = block.id;
            widgetEl.dataset.image = block.image;
            widgetEl.dataset.url = block.url;
            widgetEl.dataset.size = block.size;
            widgetEl.dataset.bgPosition = block.bg_position;

            // Стили
            widgetEl.style.setProperty('--bg-image', `url(${block.image})`);
            widgetEl.style.setProperty('--bg-position', block.bg_position);
            widgetEl.style.backgroundImage = `url(${block.image})`;
            widgetEl.style.backgroundPosition = block.bg_position;
            widgetEl.classList.toggle('large', block.size === 'large');
            widgetEl.classList.toggle('small', block.size === 'small');
        } catch (err) {
            console.error("Ошибка при сохранении блока:", err);
            blockUrlInput.focus();
            return;
        } finally {
            isSaving = false;
            saveButton.disabled = false;
            saveButton.classList.remove("disabled");
        }
    });

    // Удаление блока
    deleteBlockBtn.addEventListener("click", async () => {
        const blockId = blockIdInput.value;
        if (!blockId) return;
        try {
            await deleteBlock(modal, blockId, controller.signal);
        } catch (err) {
            console.error("Ошибка при удалении блока:", err);
        }
    });
    resetBlockForm();
});