import { openModal, closeModal, registerModalCloseHandlers } from '/mixlink/widgets/block/modalUtils.js';
import { saveBlock, deleteBlock } from '/mixlink/widgets/block/siteManager.js';

document.addEventListener("DOMContentLoaded", () => {
    const saveButton = document.getElementById("save-image-button");
    const deleteBlockBtn = document.getElementById("delete-image-button");
    const imageForm = document.getElementById("image-form");
    const imagePlaceholder = document.getElementById("image-placeholder");
    // const placeholderImg = document.getElementById("placeholder-img");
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

    let controller = new AbortController();
    let isSaving = false;
    let cropper;

    // Функция для очистки / инициализации формы блока
    function resetBlockForm() {
        imageForm.reset();
        if (cropper) {
            cropper.destroy();
            cropper = null;
        }
        document.getElementById('cropper-image').src = '/mixlink/basic/images/add-image.svg';
        // imagePlaceholder.style.backgroundImage = '';
        // imagePlaceholder.style.backgroundSize = "cover";
        // imagePlaceholder.style.backgroundPosition = '0px 0px';
        imagePlaceholder.classList.toggle("large", true);
        imagePlaceholder.classList.remove("small");
        sizeButtons.forEach(btn => btn.classList.toggle("active", btn.dataset.size === "large"));
        hiddenSizeInput.value = "large";
        // placeholderImg.style.display = "block";
        changeImageBtn.style.display = "none";
        blockUrlInput.value = '';
        blockIdInput.value = '';
        deleteBlockBtn.style.display = "none";
        existingImageInput.value = '';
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

        // визуально
        sizeButtons.forEach(btn => btn.classList.toggle('active', btn.dataset.size === size));
        imagePlaceholder.classList.toggle('large', size === 'large');
        imagePlaceholder.classList.toggle('small', size === 'small');
        imagePlaceholder.style.backgroundImage  = `url(${img})`;
        imagePlaceholder.style.backgroundPosition = pos;
        // placeholderImg.style.display = 'none';
        changeImageBtn.style.display = 'block';
        deleteBlockBtn.style.display = 'block';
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
        }
        openModal(modal);
    });

    // Закрытие модалки крестиком и кликом по фону
    registerModalCloseHandlers(modal, resetBlockForm, controller);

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
        // if (!imagePlaceholder.style.backgroundImage) fileInput.click();
        if (!fileInput.files.length) fileInput.click();
    });
    changeImageBtn.addEventListener("click", () => fileInput.click());

    // // Обработчик изменения файла
    // fileInput.addEventListener("change", () => {
    //     const file = fileInput.files[0];
    //     if (!file) return;

    //     // Проверка типа файла
    //     const reader = new FileReader();
    //     reader.onload = e => {
    //         const img = new Image();
    //         img.onload = () => {
    //             imagePlaceholder.dataset.naturalWidth = img.width;
    //             imagePlaceholder.dataset.naturalHeight = img.height;
    //             imagePlaceholder.style.backgroundImage = `url(${e.target.result})`;
    //             imagePlaceholder.style.backgroundSize = "cover";
    //             imagePlaceholder.style.backgroundPosition = "0px 0px";
    //             placeholderImg.style.display = "none";
    //             changeImageBtn.style.display = "block";
    //         };
    //         img.src = e.target.result;
    //     };
    //     reader.readAsDataURL(file);
    // });




    // Перетаскивание изображения
    fileInput.addEventListener("change", () => {
        const file = fileInput.files[0];
        if (!file) return;

        const reader = new FileReader();
        reader.onload = e => {
            const imgEl = document.getElementById('cropper-image');
            imgEl.src = e.target.result;

            // Скрываем placeholder
            // (уберите все упоминания imagePlaceholder.style.background*)
            // placeholderImg.style.display = "none";
            changeImageBtn.style.display = "block";

            // Удаляем старый cropper, если был
            if (cropper) cropper.destroy();

            // Создаём новый
            cropper = new Cropper(imgEl, {
            viewMode: 1,           // Привязать к границам контейнера
            aspectRatio: NaN,      // Без фиксированного соотношения
            dragMode: 'move',      // Перетаскиваем картинку внутри рамки
            autoCropArea: 1,       // Отображаем сразу всё изображение
            background: false,
            movable: true,
            zoomable: true,
            scalable: false,
            crop: event => {
                // При движении обновляем скрытое поле позиции
                const data = event.detail;
                // data.x, data.y, data.width, data.height
                // Сохраним их строкой JSON или в любом формате, который ждёт бэк
                bgPositionInput.value = JSON.stringify({
                x: Math.round(data.x),
                y: Math.round(data.y),
                width: Math.round(data.width),
                height: Math.round(data.height),
                scaleX: data.scaleX,
                scaleY: data.scaleY,
                rotate: data.rotate
                });
            }
            });

            // Показываем кнопку изменить
            // placeholderImg.style.display = "none";
            changeImageBtn.style.display = "block";
        };
        reader.readAsDataURL(file);
    });




    // let isDragging = false, startX, startY, initX, initY;

    // imagePlaceholder.addEventListener('mousedown', (e) => {
    //     if (!imagePlaceholder.style.backgroundImage) return;
    //     isDragging = true;
    //     startX = e.clientX;
    //     startY = e.clientY;

    //     [initX, initY] = imagePlaceholder.style.backgroundPosition
    //         .match(/(-?\d+)px\s+(-?\d+)px/)
    //         .slice(1).map(Number);

    //     const { clientWidth: cw, clientHeight: ch } = imagePlaceholder;
    //     const nw = +imagePlaceholder.dataset.naturalWidth;
    //     const nh = +imagePlaceholder.dataset.naturalHeight;
    //     if (nw && nh) {
    //         const scale = Math.max(cw / nw, ch / nh);
    //         imagePlaceholder.dataset.minX = cw - nw * scale;
    //         imagePlaceholder.dataset.minY = ch - nh * scale;
    //     }
    // });

    // document.addEventListener("mousemove", e => {
    //     if (!isDragging) return;
    //     let x = initX + (e.clientX - startX);
    //     let y = initY + (e.clientY - startY);
    //     const minX = +imagePlaceholder.dataset.minX || 0;
    //     const minY = +imagePlaceholder.dataset.minY || 0;
    //     imagePlaceholder.style.backgroundPosition =
    //         `${Math.max(minX, Math.min(0, x))}px ${Math.max(minY, Math.min(0, y))}px`;
    // });
    // document.addEventListener("mouseup", () => { isDragging = false; });

    function blobFromCropper(canvas) {
        return new Promise(resolve => {
            canvas.toBlob(blob => resolve(blob), 'image/png');
        });
    }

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
        if (!blockId && !file) {
            showNotification("Для нового блока необходимо загрузить изображение.");
            isSaving = false;
            saveButton.disabled = false;
            return;
        }

        // Проверка, начинается ли URL с http:// или https://
        const url = blockUrlInput.value.trim();
        if (url && !/^https?:\/\//i.test(url)) {
            showNotification("URL должен начинаться с http:// или https://");
            isSaving = false;
            saveButton.disabled = false;
            return;
        }

        // Собираем formData
        const formData = new FormData(imageForm);
        formData.append("block_type", imageForm.dataset.type);

        // Сохраняем позицию
        // const [bgX, bgY] = imagePlaceholder.style.backgroundPosition.split(' ');
        bgPositionInput.value = `${bgX||'0px'} ${bgY||'0px'}`;

        // ─── ЛОГИРУЕМ ПЕЙЛОАД ───
        for (let [key, val] of formData.entries()) {
            console.log('[IMAGE block]', key, val);
        }
        let block;

        if (cropper) {
            // Получим итоговое кроп-изображение сразу в base64 (preview) или Blob:
            const canvas = cropper.getCroppedCanvas({width: 800, height: 600});
            const blob = await blobFromCropper(canvas);
            formData.append('cropped_image', blob, 'cropped.png');
            try {
                block = await saveBlock(formData, controller.signal);
            } catch (err) {
                console.error("Ошибка при сохранении блока:", err);
                isSaving = false;
                saveButton.disabled = false;
                saveButton.classList.remove("disabled");
                return;
            }
        } else {
            try {
                block = await saveBlock(formData, controller.signal);
            } catch (err) {
                console.error("Ошибка при сохранении блока:", err);
                isSaving = false;
                saveButton.disabled = false;
                saveButton.classList.remove("disabled");
                return;
            }
        }

        // try {
        //     block = await saveBlock(formData, controller.signal);
        // } catch (err) {
        //     console.error("Ошибка при сохранении блока:", err);
        //     isSaving = false;
        //     saveButton.disabled = false;
        //     saveButton.classList.remove("disabled");
        //     return;
        // }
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
        } catch (err) {
            console.error("Ошибка при удалении блока:", err);
        }
    });
    resetBlockForm();
});