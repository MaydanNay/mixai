document.addEventListener("DOMContentLoaded", function () {
    const deleteBtn = document.getElementById("delete-youtube-block");
    const inputField = document.getElementById("youtube-link-input");
    const blockIdField = document.getElementById("block-id");
    const selectorInputs = document.querySelectorAll("input[name='displayType']");

    const thumbnail = document.getElementById("youtube-thumbnail");
    const link = document.getElementById("youtube-link");
    const preview = document.getElementById("youtube-preview");
    const bg = document.getElementById("youtube-bg");
    const widgetContainer = document.getElementById("youtube-widget");
    const container = document.getElementById("youtube-container");

    if (!window.isEditMode) return;
    const widgets = document.querySelectorAll(".widget[data-type='youtube']");

    function resetYouTubePreview() {
        link.removeAttribute("href");
        link.removeAttribute("target");
        link.classList.add("disabled");

        thumbnail.style.backgroundImage = "none";
        thumbnail.style.display = "none";

        preview.querySelector(".youtube-placeholder").style.display = "flex";
        bg.style.background = "none";

        // Скрыть видео
        widgetContainer.style.display = "none";
        container.innerHTML = "";
    }

    widgets.forEach(widget => {
        widget.addEventListener("click", function (e) {
            e.preventDefault();
            openModal(document.getElementById("modal-youtube"));

            // ======== Заполняем поля в модалке ========
            const existingId = this.dataset.id  || "";
            const existingUrl = this.dataset.url || "";
            const existingType = widget.dataset.displayType || "cover";

            if (existingId) {
                inputField.value = existingUrl;
                blockIdField.value = existingId;
                deleteBtn.style.display = "inline-block";
                inputField.dispatchEvent(new Event("input"));
            } else {
                inputField.value   = "";
                blockIdField.value = "";
                deleteBtn.style.display = "none";
                resetYouTubePreview();
            }

            // Сброс выбора на обложку по умолчанию
            selectorInputs.forEach(r => r.checked = (r.value === existingType));
            showDisplayMode(existingType, extractYouTubeID(inputField.value.trim()));
        });
    });

    // Закрытие модалок по крестику или клику вне контента
    document.querySelectorAll(".close-modal-button").forEach(btn =>
        btn.addEventListener("click", () => closeModal(btn.closest(".modal-wrapper")))
    );
    document.querySelectorAll(".modal-wrapper").forEach(modal =>
        modal.addEventListener("click", e => {
            if (e.target === modal) closeModal(modal);
        })
    );

    // --- YouTube preview logic ---
    const input = document.getElementById("youtube-link-input");
    // const colorThief = new ColorThief();

    // Показывать нужный блок (cover или video)
    function showDisplayMode(mode, videoId = null) {
        if (mode === "cover") {
            document.querySelector(".youtube-preview-wrapper").style.display = "";
            widgetContainer.style.display = "none";
        } else if (mode === "video" && videoId) {
            document.querySelector(".youtube-preview-wrapper").style.display = "none";
            widgetContainer.style.display = "block";
            // Встраиваем iframe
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
        const mode = document.querySelector("input[name='displayType']:checked").value;
        const videoId = extractYouTubeID(input.value.trim());
        showDisplayMode(mode, videoId);
      });
    });

    input.addEventListener("input", () => {
        const url = input.value.trim();
        const videoId = extractYouTubeID(url);

        if (videoId) {
            const videoUrl = `https://www.youtube.com/watch?v=${videoId}`;
            const imgUrl = `https://img.youtube.com/vi/${videoId}/hqdefault.jpg`;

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
            const currentMode = document.querySelector("input[name='displayType']:checked").value;
            showDisplayMode(currentMode, videoId);

        } else {
            resetYouTubePreview();
        }
    });

    // Блокировка перехода по ссылке, если она неактивна
    link.addEventListener("click", (e) => {
        if (!link.href || link.classList.contains("disabled")) {
            e.preventDefault();
        }
    });

    // --- Вспомогательные функции ---
    function extractYouTubeID(url) {
        const regExp = /(?:youtu\.be\/|v=|\/embed\/|shorts\/|watch\?v=)([a-zA-Z0-9_-]{11})/;
        const match = url.match(regExp);
        return match ? match[1] : null;
    }

    function openModal(modal) {
        modal.classList.add("active");
        document.body.classList.add("modal-open");
    }

    function closeModal(modal) {
          if (!modal) return; // <<< просто выходим, если нет модалки
        modal.classList.remove("active");
        setTimeout(() => {
            if (document.querySelectorAll(".modal-wrapper.active").length === 0) {
                document.body.classList.remove("modal-open");
                document.body.style.overflow = "auto";
            }
        }, 100);
    }

    resetYouTubePreview();

    const btnSave = document.getElementById('save-youtube-block');
    if (btnSave) {
        btnSave.addEventListener('click', async () => {
            const url = document.getElementById('youtube-link-input').value.trim();
            const blockId = document.getElementById('block-id').value || null;

            if (!url) {
                showNotification('Введите ссылку на YouTube');
                return;
            }

            // Создаём объект FormData
            const formData = new FormData();
            formData.append('url', url);
            const displayType = document.querySelector("input[name='displayType']:checked").value;
            formData.append('display_type', displayType);
            if (blockId) {
                formData.append('block_id', blockId);
            }

            try {
                const response = await fetch('/mixlink/save-youtube-block', {
                    method: 'POST',
                    body: formData
                });

                if (!response.ok) {
                    const err = await response.text();
                    console.log('Ошибка сервера:', err);
                    throw new Error(err || 'Ошибка на сервере');
                }
                window.location.reload();
            } catch (e) {
                showNotification('Не удалось сохранить: ' + e.message);
            }
        });
    }

    // Удаление блока
    const deleteBlockBtn = document.querySelector(".delete-block-btn");
    if (deleteBlockBtn) {
        // === Удаление блока ===
        deleteBlockBtn.addEventListener("click", async () => {
            const blockId = document.getElementById("block-id").value;
            if (!blockId) return;

            try {
                await deleteBlock(blockId);
                const el = document.querySelector(`.widget[data-id="${blockId}"]`);
                if (el) el.remove();
            } catch (e) {
                console.error("Ошибка при удалении блока:", e);
                showNotification("Ошибка при удалении блока: " + e.message);
            }
        });
    }

    //     try {
    //         const response = await fetch(`/mixlink/delete-youtube-block?block_id=${blockId}`, { 
    //             method: "DELETE" 
    //         });

    //         if (response.ok) {
    //             closeModal(document.getElementById("modal-youtube"));
    //             location.reload();
    //         } else {
    //             console.error("Ошибка при удалении блока");
    //         }
    //     } catch (error) {
    //         console.error("Ошибка при отправке запроса:", error);
    //     }
    // });
});
