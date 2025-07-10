import { openModal, closeModal, registerModalCloseHandlers } from '/mixlink/widgets/block/modalUtils.js';
import { saveBlock, deleteBlock } from '/mixlink/widgets/block/siteManager.js';

document.addEventListener("DOMContentLoaded", function () {
    let controller = new AbortController();
    let isSaving = false;

    const saveButton = document.getElementById("save-youtube-button");
    const deleteBlockBtn = document.getElementById("delete-youtube-button");
    const inputField = document.getElementById("youtube-link-input");
    const blockIdField = document.getElementById("block-id");
    const thumbnail = document.getElementById("youtube-thumbnail");
    const link = document.getElementById("youtube-link");
    const preview = document.getElementById("youtube-preview");
    const bg = document.getElementById("youtube-bg");
    const widgetContainer = document.getElementById("youtube-widget");
    const container = document.getElementById("youtube-container");
    const selectorInputs = document.querySelectorAll("input[name='display_type']");
    const containerAll = document.querySelector('.widget-container');
    const template = containerAll.querySelector('.widget.template[data-type="youtube"]');
    const modal = document.getElementById("modal-youtube");

    if (!window.isEditMode) return;
    const widgets = document.querySelectorAll(".widget[data-type='youtube']");

    function resetYouTubeForm() {
        // Сброс полей формы
        youtubeForm.reset();
        blockIdField.value = "";
        selectorInputs.forEach(r => r.checked = (r.value === 'cover'));
        inputField.value = "";

        // Сброс превью
        thumbnail.style.backgroundImage = "none";
        thumbnail.style.display = "none";
        preview.querySelector(".youtube-placeholder").style.display = "flex";
        bg.style.background = "none";

        // Скрыть встроенное видео
        widgetContainer.style.display = "none";
        container.innerHTML = "";

        controller = new AbortController();
    }

    function populateYouTubeForm(widget) {
        // Вычитываем data‑атрибуты
        const id    = widget.dataset.id    || "";
        const url   = widget.dataset.url   || "";
        const mode  = widget.dataset.displayType || "cover";

        blockIdField.value = id;
        inputField.value   = url;
        selectorInputs.forEach(r => r.checked = (r.value === mode));

        if (id) {
            deleteBlockBtn.style.display = "inline-block";
            inputField.dispatchEvent(new Event("input"));  // заполнит превью
        } else {
            deleteBlockBtn.style.display = "none";
            resetYouTubeForm();
        }
        // отобразить превью в нужном режиме
        showDisplayMode(mode, extractYouTubeID(url));
    }

    function resetYouTubePreview() {
        // Сброс полей
        link.removeAttribute("href");
        link.removeAttribute("target");
        link.classList.add("disabled");
        thumbnail.style.backgroundImage = "none";
        thumbnail.style.display = "none";

        // Сброс превью
        preview.querySelector(".youtube-placeholder").style.display = "flex";
        bg.style.background = "none";

        // Скрыть видео
        widgetContainer.style.display = "none";
        container.innerHTML = "";

        // Обновление контроллер для новых запросов
        controller = new AbortController();

        // Сброс radio кнопок и URL
        selectorInputs.forEach(r => r.checked = (r.value === 'cover'));
        inputField.value = '';
        blockIdField.value = '';
    }

    // Закрытие модалки крестиком и кликом по фону
    registerModalCloseHandlers(modal, resetYouTubePreview, controller);

    // Открытие модалки при клике на виджет
    widgets.forEach(widget => {
        widget.addEventListener("click", function (e) {
            e.preventDefault();

            document.querySelectorAll(".modal-wrapper.active").forEach(modal => closeModal(modal));
            
            // В зависимости от наличия id — сброс или заполнение
            if (widget.dataset.id) {
                populateYouTubeForm(widget);
            } else {
                resetYouTubeForm();
            }
            openModal(modal);

            // Заполняем поля в модалке
            const existingId = this.dataset.id  || "";
            const existingUrl = this.dataset.url || "";
            const existingType = widget.dataset.displayType || "cover";

            if (existingId) {
                inputField.value = existingUrl;
                blockIdField.value = existingId;
                deleteBlockBtn.style.display = "inline-block";
                inputField.dispatchEvent(new Event("input"));
            } else {
                inputField.value   = "";
                deleteBlockBtn.style.display = "none";
                resetYouTubePreview();
            }
            // Сброс выбора на обложку по умолчанию
            selectorInputs.forEach(r => r.checked = (r.value === existingType));
            showDisplayMode(existingType, extractYouTubeID(inputField.value.trim()));
        });
    });

    // --- YouTube preview logic ---
    // const input = document.getElementById("youtube-link-input");
    // const colorThief = new ColorThief();

    // Показывать нужный блок (cover или video)
    function showDisplayMode(mode, videoId = null) {
        if (mode === "cover") {
            document.querySelector(".youtube-preview-wrapper").style.display = "";
            widgetContainer.style.display = "none";
        } else if (mode === "video" && videoId) {
            document.querySelector(".youtube-preview-wrapper").style.display = "none";
            widgetContainer.style.display = "block";
            container.innerHTML = `
                <iframe src="https://www.youtube.com/embed/${videoId}"
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                    allowfullscreen>
                </iframe>
            `;
        }
    }

    // Реакция на выбор переключателя
    selectorInputs.forEach(radio => {
        radio.addEventListener("change", () => {
            const mode = document.querySelector("input[name='display_type']:checked").value;
            const videoId = extractYouTubeID(inputField.value.trim());
            showDisplayMode(mode, videoId);
        });
    });

    inputField.addEventListener("input", () => {
        const url = inputField.value.trim();
        const videoId = extractYouTubeID(url);

        if (url && !videoId) {
            showNotification("Некорректная ссылка на YouTube");
            resetYouTubePreview();
            return;
        }

        if (videoId) {
            const videoUrl = `https://www.youtube.com/watch?v=${videoId}`;
            const imgUrl = `https://img.youtube.com/vi/${videoId}/hqdefault.jpg`;

            // Обновляем ссылку
            link.href = videoUrl;
            link.classList.remove("disabled");
            link.setAttribute("target", "_blank");

            // Сбросить фон и скрыть превью
            thumbnail.style.backgroundImage = "none";
            thumbnail.style.display = "none";

            // Загружаем изображение
            const img = new Image();
            img.crossOrigin = "anonymous";
            img.src = imgUrl;

            // Устанавливаем обработчик загрузки
            img.onload = () => {
                thumbnail.style.backgroundImage = `url(${imgUrl})`;
                thumbnail.style.display = "block";
                preview.querySelector(".youtube-placeholder").style.display = "none";

                // try {
                //     const palette = colorThief.getPalette(img, 5);
                //     const gradientColors = palette
                //         .map((color, index) => {
                //             const rgb = `rgb(${color[0]}, ${color[1]}, ${color[2]})`;
                //             const pos = (index + 1) * 20;
                //             return `${rgb} ${pos}%`;
                //         })
                //         .join(", ");

                //     bg.style.background = `radial-gradient(circle at center, ${gradientColors})`;
                // } catch (e) {
                //     bg.style.background = "none";
                // }
            };
            // Обновляем отображение в зависимости от текущего выбора
            const mode = document.querySelector("input[name='display_type']:checked").value;
            showDisplayMode(mode, videoId);
        } else {
            resetYouTubePreview();
        }
    });

    // Блокировка перехода по ссылке, если она неактивна
    link.addEventListener("click", (e) => {
        if (!link.href || link.classList.contains("disabled")) e.preventDefault();
    });

    // --- Вспомогательные функции ---
    function extractYouTubeID(url) {
        const regExp = /(?:youtu\.be\/|youtube\.com\/(?:watch\?v=|embed\/|shorts\/|v\/))([a-zA-Z0-9_-]{11})/;
        const match = url.match(regExp);
        return match ? match[1] : null;
    }

    resetYouTubePreview();

    const youtubeForm = document.getElementById("youtube-form");
    youtubeForm.addEventListener("submit", async function(e) {
        e.preventDefault();
        if (isSaving) return;
        isSaving = true;
        saveButton.disabled = true;

        // const blockId = document.getElementById('block-id').value || null;
        // const displayType = document.querySelector("input[name='display_type']:checked").value;

        const url = inputField.value.trim();
        if (!url) {
            showNotification("Укажите ссылку на YouTube");
            isSaving = false;
            saveButton.disabled = false;
            return;
        }

        const formData = new FormData(youtubeForm);
        formData.append('block_type', youtubeForm.dataset.type);
        // formData.append('url', url);
        // formData.append('display_type', displayType);
        // formData.append('block_id', blockId);

        let block;
        try {
            block = await saveBlock(formData, controller.signal);
        } catch (err) {
            console.error("Ошибка при сохранении блока:", err);
            isSaving = false;
            saveButton.disabled = false;
            return;
        }
        resetYouTubePreview();
    
        let widgetEl = containerAll.querySelector(`.widget[data-id="${block.id}"]`);
        if (!widgetEl) {
            widgetEl = template.cloneNode(true);
            widgetEl.classList.remove('template');
            containerAll.prepend(widgetEl);
        }

        // Обновляем атрибуты
        widgetEl.dataset.id = block.id;
        widgetEl.dataset.url = block.url;
        widgetEl.dataset.displayType = block.display_type;

        // Настраиваем превью в списке (если нужно)
        const thumb = widgetEl.querySelector('.youtube-thumbnail');
        if (block.display_type === 'cover') {
            widgetEl.querySelector('.youtube-thumbnail').style.backgroundImage = `url(https://img.youtube.com/vi/${extractYouTubeID(block.url)}/hqdefault.jpg)`;
        } else {
            // для видео‑режима можно вставить iframe-превью или иконку
        }
        
        // сброс кнопки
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
});
