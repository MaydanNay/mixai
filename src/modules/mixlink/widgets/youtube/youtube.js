// src/modules/mixlink/widgets/youtube/youtube.js

import { openModal, closeModal, registerModalCloseHandlers } from '/mixlink/widgets/block/modalUtils.js';
import { saveBlock, deleteBlock } from '/mixlink/widgets/block/siteManager.js';

document.addEventListener("DOMContentLoaded", function () {
    // Найдём элементы (без assume — используем безопасные ссылки)
    const saveButton = document.getElementById("save-youtube-button");
    const deleteBlockBtn = document.getElementById("delete-youtube-button");
    const youtubeForm = document.getElementById("youtube-form");
    const blockIdField = document.getElementById("block-id");
    const inputField = document.getElementById("youtube-link-input");
    const previewWrapper = document.querySelector(".youtube-preview-wrapper");
    const preview = document.getElementById("youtube-preview");
    const placeholder = preview?.querySelector(".youtube-placeholder") || null;
    const thumbnail = document.getElementById("youtube-thumbnail");
    const linkEl = document.getElementById("youtube-link");
    const bg = document.getElementById("youtube-bg");
    const widgetWrap = document.getElementById("youtube-widget");
    const widgetContainer = document.getElementById("youtube-container");
    const containerAll = document.querySelector('.widget-container');
    const template = containerAll ? containerAll.querySelector('.widget.template[data-type="youtube"]') : null;
    const modal = document.getElementById("modal-youtube");
    const displayTypeInput = document.getElementById("display-type-value");
    const optionRadios = document.querySelectorAll("input[name='display_option']");

    // Если на странице нет модалки/контейнера — просто ничего не инициализируем
    if (!containerAll || !modal || !youtubeForm) return;

    // safe helper для изменения стилей: проверяем перед использованием
    function safeStyle(el, prop, value) {
        if (!el) return;
        el.style[prop] = value;
    }

    let controller = new AbortController();
    let isSaving = false;

    function resetYouTubeForm() {
        youtubeForm.reset();
        if (blockIdField) blockIdField.value = "";
        if (inputField) inputField.value = "";
        if (displayTypeInput) displayTypeInput.value = 'cover';
        optionRadios.forEach(r => { if (r) r.checked = (r.value === 'cover'); });

        if (linkEl) linkEl.removeAttribute("href");
        if (linkEl) linkEl.classList.add("disabled");
        if (placeholder) safeStyle(placeholder, 'display', 'flex');
        if (thumbnail) { thumbnail.style.backgroundImage = "none"; thumbnail.style.display = "none"; }
        if (bg) bg.style.background = "none";
        if (previewWrapper) previewWrapper.style.display = "";
        if (widgetWrap) widgetWrap.style.display = "none";
        if (widgetContainer) widgetContainer.innerHTML = "";

        if (deleteBlockBtn) deleteBlockBtn.style.display = "none";

        // сброс controller
        try { controller.abort(); } catch (e) {}
        controller = new AbortController();
    }

    function extractYouTubeID(url) {
        if (!url) return null;
        const re = /(?:youtu\.be\/|youtube\.com\/(?:watch\?v=|embed\/|shorts\/|v\/))([a-zA-Z0-9_-]{11})/;
        const match = url.match(re);
        return match ? match[1] : null;
    }


    // Показывать нужный блок (cover или video)
    function showDisplayMode(mode, videoId = null) {
        if (mode === "cover") {
            if (previewWrapper) previewWrapper.style.display = "";
            if (widgetWrap) widgetWrap.style.display = "none";
        } else if (mode === "video" && videoId) {
            if (previewWrapper) previewWrapper.style.display = "none";
            if (widgetWrap) {
                widgetWrap.style.display = "block";
                if (widgetContainer) {
                    widgetContainer.innerHTML = "";
                    const iframe = document.createElement("iframe");
                    iframe.src = `https://www.youtube.com/embed/${videoId}`;
                    iframe.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture";
                    iframe.allowFullscreen = true;
                    widgetContainer.appendChild(iframe);
                }
            }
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
        displayTypeInput.value = mode;
        optionRadios.forEach(r => r.checked = (r.value === mode));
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
    optionRadios.forEach(radio => {
        radio.addEventListener("change", () => {
            displayTypeInput.value = radio.value;
            const videoId = extractYouTubeID(inputField.value.trim());
            showDisplayMode(radio.value, videoId);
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
            const mode = document.querySelector("input[name='display_option']:checked").value;
            showDisplayMode(mode, videoId);
        }, 300);
    });

    // Блокировка перехода по ссылке, если она неактивна
    linkEl.addEventListener("click", (e) => {
        if (!linkEl.href || linkEl.classList.contains("disabled")) e.preventDefault();
    });

    // Сабмит формы
    youtubeForm.addEventListener("submit", async function(e) {
        e.preventDefault();
        if (isSaving) return;

        const url = inputField.value.trim();
        if (!url) {
            showNotification("Укажите ссылку на YouTube");
            return;
        }

        isSaving = true;
        saveButton.disabled = true;

        const formData = new FormData(youtubeForm);
        formData.append('block_type', youtubeForm.dataset.type);
        formData.set('block_id', blockIdField.value);

        // ─── ЛОГИРУЕМ ПЕЙЛОАД ───
        for (let [key, val] of formData.entries()) { console.log('[YOUTUBE block]', key, val); }

        let block;
        try {
            block = await saveBlock(modal, formData, controller.signal);
            resetYouTubeForm();

            let widgetEl = containerAll.querySelector(`.widget[data-id="${block.id}"]`);
            if (!widgetEl) {
                widgetEl = template.cloneNode(true);
                widgetEl.classList.remove('template');
                widgetEl.classList.add('youtube-widget');
                widgetEl.style.display = '';
                const divider = containerAll.querySelector('.content-divider');
                containerAll.insertBefore(widgetEl, divider);
            }

            // затираем старое содержимое, оставляем drag-handle
            const handle = widgetEl.querySelector('.drag-handle');
            widgetEl.innerHTML = '';
            widgetEl.appendChild(handle);

            // Создаём обёртку
            const youtubeContainer = document.createElement('div');
            youtubeContainer.className = 'youtube-container';

            // выясняем, где хранится id
            const vid = extractYouTubeID(block.url);
            if (block.display_type === "cover") {
                const thumbEl = document.createElement('div');
                thumbEl.className = 'youtube-thumbnail';
                thumbEl.style.backgroundImage = `url(https://img.youtube.com/vi/${vid}/hqdefault.jpg)`;
                youtubeContainer.appendChild(thumbEl);
            } else if (block.display_type === "video") {
                const iframe = document.createElement('iframe');
                iframe.src = `https://www.youtube.com/embed/${vid}`;
                iframe.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture";
                iframe.allowFullscreen = true;
                youtubeContainer.appendChild(iframe);
            }

            // Добавляем контейнер в widgetEl
            widgetEl.appendChild(youtubeContainer);

            // 1) синхронизируем data‑attrs
            widgetEl.dataset.id = block.id;
            widgetEl.dataset.url = block.url;
            widgetEl.dataset.videoId = vid;
            widgetEl.dataset.displayType = block.display_type;
        } catch (err) {
            console.error("Ошибка при сохранении блока:", err);
            inputField.focus();
            return;
        } finally {
            isSaving = false;
            saveButton.disabled = false;
        }
    });

    // Удаление блока
    if (deleteBlockBtn) {
        deleteBlockBtn.addEventListener("click", async () => {
            const blockId = document.getElementById("block-id").value;
            if (!blockId) return;
            try {
                await deleteBlock(modal, blockId, controller.signal);
            } catch (e) {
                console.error("Ошибка при удалении блока:", e);
            }
        });
    }
    resetYouTubeForm();
});
