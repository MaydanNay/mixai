import { openModal, closeModal, registerModalCloseHandlers } from '/mixlink/widgets/block/modalUtils.js';
import { saveBlock, deleteBlock } from '/mixlink/widgets/block/siteManager.js';

document.addEventListener("DOMContentLoaded", function () {
    const saveButton = document.getElementById("save-youtube-button");
    const deleteBlockBtn = document.getElementById("delete-youtube-button");
    const youtubeForm = document.getElementById("youtube-form");
    const blockIdField = document.getElementById("block-id");
    const inputField = document.getElementById("youtube-link-input");
    const selectorInputs = document.querySelectorAll("input[name='display_type']");
    const previewWrapper = document.querySelector(".youtube-preview-wrapper");
    const preview = document.getElementById("youtube-preview");
    const placeholder = preview.querySelector(".youtube-placeholder");
    const thumbnail = document.getElementById("youtube-thumbnail");
    const linkEl = document.getElementById("youtube-link");
    const bg = document.getElementById("youtube-bg");
    const widgetWrap = document.getElementById("youtube-widget");
    const widgetContainer = document.getElementById("youtube-container");
    const containerAll = document.querySelector('.widget-container');
    const template = containerAll.querySelector('.widget.template[data-type="youtube"]');
    const modal = document.getElementById("modal-youtube");
    const displayType = document.getElementById("display-type-value")
    let controller = new AbortController();
    let isSaving = false;

    function resetYouTubeForm() {
        youtubeForm.reset();
        blockIdField.value = "";
        inputField.value = "";
        displayType.value = 'cover'; 
        selectorInputs.forEach(r => r.checked = (r.value === 'cover'));

        // превью
        linkEl.removeAttribute("href");
        linkEl.classList.add("disabled");
        placeholder.style.display = "flex";
        thumbnail.style.backgroundImage = "none";
        thumbnail.style.display = "none";
        bg.style.background = "none";
        previewWrapper.style.display = "";
        widgetWrap.style.display = "none";
        widgetContainer.innerHTML = "";

        // кнопки
        deleteBlockBtn.style.display = "none";

        // сброс controller
        controller.abort();
        controller = new AbortController();
    }

    // --- Вспомогательные функции ---
    function extractYouTubeID(url) {
        const re = /(?:youtu\.be\/|youtube\.com\/(?:watch\?v=|embed\/|shorts\/|v\/))([a-zA-Z0-9_-]{11})/;
        const match = url.match(re);
        return match ? match[1] : null;
    }

    // Показывать нужный блок (cover или video)
    function showDisplayMode(mode, videoId = null) {
        if (mode === "cover") {
            previewWrapper.style.display = "";
            widgetWrap.style.display = "none";
        } else if (mode === "video" && videoId) {
            previewWrapper.style.display = "none";
            widgetWrap.style.display = "block";
            widgetContainer.innerHTML = "";
            const iframe = document.createElement("iframe");
            iframe.src = `https://www.youtube.com/embed/${videoId}`;
            iframe.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture";
            iframe.allowFullscreen = true;
            widgetContainer.appendChild(iframe);
        }
    }

    function populateYouTubeForm(widget) {
        resetYouTubeForm();
        
        // Вычитываем data‑атрибуты
        const id = widget.dataset.id || "";
        const url = widget.dataset.url || "";
        const mode = widget.dataset.displayType || "cover";

        blockIdField.value = id;
        inputField.value = url;
        displayType.value = mode;
        selectorInputs.forEach(r => r.checked = (r.value === mode));
        deleteBlockBtn.style.display = id ? "" : "none";

        // запомним ID и обновим превью
        const videoId = extractYouTubeID(url);
        if (videoId) {
            // превью-обложка
            const thumbUrl = `https://img.youtube.com/vi/${videoId}/hqdefault.jpg`;
            thumbnail.style.backgroundImage = `url(${thumbUrl})`;
            thumbnail.style.display = "block";
            placeholder.style.display = "none";
            linkEl.href = `https://www.youtube.com/watch?v=${videoId}`;
            linkEl.target = "_blank";
            linkEl.classList.remove("disabled");
        }

        // отобразить превью в нужном режиме
        showDisplayMode(mode, videoId);
    }

    // Открытие модального окна
    containerAll.addEventListener('click', (e) => {
        const widget = e.target.closest('.widget[data-type="youtube"]');
        if (!widget) return;
        const opened = document.querySelector(".modal-wrapper.active");
        if (opened) closeModal(opened);

        if (widget.dataset.id) {
            populateYouTubeForm(widget);
        } else {
            resetYouTubeForm();
        }
        openModal(modal);
    });

    // Закрытие модалки крестиком и кликом по фону
    registerModalCloseHandlers(modal, resetYouTubeForm, controller);

    // --- YouTube preview logic ---
    // const input = document.getElementById("youtube-link-input");
    // const colorThief = new ColorThief();

    // Реакция на выбор переключателя
    selectorInputs.forEach(radio => {
        radio.addEventListener("change", () => {
            const mode = document.querySelector("input[name='display_type']:checked").value;
            displayType.value = mode;
            const videoId = extractYouTubeID(inputField.value.trim());
            showDisplayMode(mode, videoId);

        });
    });

    let debounce;
    inputField.addEventListener("input", () => {
        clearTimeout(debounce);
        debounce = setTimeout(() => {
            const url = inputField.value.trim();
            const videoId = extractYouTubeID(url);
            if (!url) {
                resetYouTubeForm();
                return;
            }
            if (!videoId) {
                showNotification("Некорректная ссылка на YouTube");
                resetYouTubeForm();
                return;
            }

            // 2) обновляем thumbnail/link
            const thumbUrl = `https://img.youtube.com/vi/${videoId}/hqdefault.jpg`;
            thumbnail.style.backgroundImage = `url(${thumbUrl})`;
            thumbnail.style.display = "block";
            placeholder.style.display = "none";
            linkEl.href = `https://www.youtube.com/watch?v=${videoId}`;
            linkEl.target = "_blank";
            linkEl.classList.remove("disabled");

            // 3) показываем нужный режим
            const mode = document.querySelector("input[name='display_type']:checked").value;
            showDisplayMode(mode, videoId);
        }, 300);
    });

    // Блокировка перехода по ссылке, если она неактивна
    linkEl.addEventListener("click", (e) => {
        if (!linkEl.href || linkEl.classList.contains("disabled")) e.preventDefault();
    });

    // --- 6. Сабмит формы ---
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
        resetYouTubeForm();

        let widgetEl = containerAll.querySelector(`.widget[data-id="${block.id}"]`);
        if (!widgetEl) {
            widgetEl = template.cloneNode(true);
            widgetEl.classList.remove('template');
            widgetEl.style.display = '';
            const thumbEl = document.createElement('div');
            thumbEl.className = 'youtube-thumbnail';
            widgetEl.appendChild(thumbEl);
            const divider = containerAll.querySelector('.content-divider');
            containerAll.insertBefore(widgetEl, divider);
        }

        // Обновляем атрибуты
        widgetEl.dataset.id = block.id;
        widgetEl.dataset.url = block.url;
        widgetEl.dataset.displayType = block.display_type;

        // Получаем ID видео
        const vid = extractYouTubeID(block.url);
        // Находим div.youtube-thumbnail внутри widgetEl
        const thumbEl = widgetEl.querySelector(".youtube-thumbnail");

        // Очищаем всё внутри widgetEl (если нужно)
        thumbEl && thumbEl.remove();

        // В зависимости от режима — рендерим картинку или iframe
        if (block.display_type === "cover") {
            // создаём заново thumbnail и вешаем обложку
            const imgEl = document.createElement('div');
            imgEl.className = 'youtube-thumbnail';
            imgEl.style.backgroundImage = `url(https://img.youtube.com/vi/${vid}/hqdefault.jpg)`;
            widgetEl.appendChild(imgEl);
        } else if (block.display_type === "video") {
            // вставляем iframe
            const iframe = document.createElement('iframe');
            iframe.src = `https://www.youtube.com/embed/${vid}`;
            iframe.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture";
            iframe.allowFullscreen = true;
            widgetEl.appendChild(iframe);
        }


        // // превью в ленте
        // const vid2 = extractYouTubeID(block.url);
        // const thumbEl = widgetEl.querySelector(".youtube-thumbnail");
        // if (block.display_type === "cover" && vid2) {
        //     thumbEl.style.backgroundImage = `url(https://img.youtube.com/vi/${vid2}/hqdefault.jpg)`;
        // }

        // сброс кнопки
        isSaving = false;
        saveButton.disabled = false;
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
    resetYouTubeForm();
});
