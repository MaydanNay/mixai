// document.addEventListener("DOMContentLoaded", function () {
//     // const widgets = document.querySelectorAll(".widget");
//     const widgets = document.querySelectorAll(".widget[data-type='youtube'][data-id]");

//     widgets.forEach(widget => {
//         widget.addEventListener("click", function () {
//             // const widgetType = this.getAttribute("data-type");
//             const widgetType = this.dataset.type;
//             // document.querySelectorAll(".modal-wrapper").forEach(modal => {
//             //     modal.classList.remove("active");
//             // });

//             // const modalToShow = document.getElementById(`modal-${widgetType}`);
//             // if (modalToShow) {
//             //     openModal(modalToShow);
//             // }

//             // Скрываем все модалки и открываем нужную
//             document.querySelectorAll(".modal-wrapper.active").forEach(m => m.classList.remove("active"));
//             const modal = document.getElementById(`modal-${widgetType}`);
//             if (!modal) return;
//             openModal(modal);

//             // ======== Заполняем поля в модалке ========
//             const existingUrl   = this.dataset.url || "";
//             const existingId    = this.dataset.id  || "";
//             const inputField    = document.getElementById("youtube-link-input");
//             const blockIdField  = document.getElementById("block-id");

//             inputField.value   = existingUrl;
//             blockIdField.value = existingId;

//             // Триггерим input, чтобы показать превью сразу
//             inputField.dispatchEvent(new Event("input"));
//         });
//     });

//     // if (widgetType === "youtube") {
//     //     const existingUrl = this.dataset.url;
//     //     const existingId  = this.dataset.id;
//     //     const inputField  = document.getElementById("youtube-link-input");
//     //     const blockIdInp  = document.getElementById("block-id");

//     //     inputField.value = existingUrl || "";
//     //     blockIdInp.value  = existingId  || "";
        
//     //     // Запустить триггер input, чтобы сразу показать превью
//     //     inputField.dispatchEvent(new Event("input"));
//     // }

//     // document.querySelectorAll(".close-modal-button").forEach(button => {
//     //     button.addEventListener("click", function () {
//     //         const modal = this.closest(".modal-wrapper");
//     //         if (modal) closeModal(modal);
//     //     });
//     // });

//     // document.querySelectorAll(".modal-wrapper").forEach(modal => {
//     //     modal.addEventListener("click", function (event) {
//     //         if (event.target === modal) closeModal(modal);
//     //     });
//     // });

//     // document.querySelectorAll(".modal-wrapper").forEach(modal => {
//     //     modal.classList.remove("active");
//     // });

//     // Закрытие модалок по крестику или клику вне контента
//     document.querySelectorAll(".close-modal-button").forEach(btn =>
//         btn.addEventListener("click", () => closeModal(btn.closest(".modal-wrapper")))
//     );
//     document.querySelectorAll(".modal-wrapper").forEach(modal =>
//         modal.addEventListener("click", e => {
//             if (e.target === modal) closeModal(modal);
//         })
//     );

//     // --- YouTube preview logic ---
//     const input = document.getElementById("youtube-link-input");
//     const thumbnail = document.getElementById("youtube-thumbnail");
//     const link = document.getElementById("youtube-link");
//     const preview = document.getElementById("youtube-preview");
//     const bg = document.getElementById("youtube-bg");
//     // const colorThief = new ColorThief();

//     input.addEventListener("input", () => {
//         const url = input.value.trim();
//         const videoId = extractYouTubeID(url);

//         if (videoId) {
//             const videoUrl = `https://www.youtube.com/watch?v=${videoId}`;
//             const imgUrl = `https://img.youtube.com/vi/${videoId}/hqdefault.jpg`;

//             link.href = videoUrl;
//             link.classList.remove("disabled");
//             link.setAttribute("target", "_blank");

//             // Сбросить фон и скрыть превью
//             thumbnail.style.backgroundImage = "none";
//             thumbnail.style.display = "none";

//             // Загружаем изображение
//             const img = new Image();
//             img.crossOrigin = "anonymous";
//             img.src = imgUrl;

//             img.onload = () => {
//                 thumbnail.style.backgroundImage = `url(${imgUrl})`;
//                 thumbnail.style.display = "block";
//                 preview.querySelector(".youtube-placeholder").style.display = "none";

//                 // try {
//                 //     const palette = colorThief.getPalette(img, 5);
//                 //     const gradientColors = palette
//                 //         .map((color, index) => {
//                 //             const rgb = `rgb(${color[0]}, ${color[1]}, ${color[2]})`;
//                 //             const pos = (index + 1) * 20;
//                 //             return `${rgb} ${pos}%`;
//                 //         })
//                 //         .join(", ");

//                 //     bg.style.background = `radial-gradient(circle at center, ${gradientColors})`;
//                 // } catch (e) {
//                 //     bg.style.background = "none";
//                 // }
//             };
//         } else {
//             resetYouTubePreview();
//         }
//     });

//     // Блокировка перехода по ссылке, если она неактивна
//     link.addEventListener("click", (e) => {
//         if (!link.href || link.classList.contains("disabled")) {
//             e.preventDefault();
//         }
//     });

//     // --- Вспомогательные функции ---
//     function extractYouTubeID(url) {
//         const regExp = /(?:youtu\.be\/|v=|\/embed\/|shorts\/|watch\?v=)([a-zA-Z0-9_-]{11})/;
//         const match = url.match(regExp);
//         return match ? match[1] : null;
//     }

//     function openModal(modal) {
//         modal.classList.add("active");
//         document.body.classList.add("modal-open");
//     }

//     function closeModal(modal) {
//         modal.classList.remove("active");
//         setTimeout(() => {
//             if (document.querySelectorAll(".modal-wrapper.active").length === 0) {
//                 document.body.classList.remove("modal-open");
//                 document.body.style.overflow = "auto";
//             }
//         }, 100);
//     }

//     function resetYouTubePreview() {
//         link.removeAttribute("href");
//         link.removeAttribute("target");
//         link.classList.add("disabled");

//         thumbnail.style.backgroundImage = "none";
//         thumbnail.style.display = "none";

//         preview.querySelector(".youtube-placeholder").style.display = "flex";
//         bg.style.background = "none";
//     }

//     // --- Сброс в начальное состояние ---
//     resetYouTubePreview();
// });

// // document.getElementById("save-block").addEventListener("click", async () => {
// //     const url = document.getElementById("youtube-link-input").value.trim();
// //     const blockId = document.getElementById("block-id").value;

// //     const formData = new FormData();
// //     formData.append("url", url);
// //     formData.append("block_id", blockId);

// //     const res = await fetch("/mixlink/save_youtube_block", {
// //         method: "POST",
// //         body: formData
// //     });
// //     if (res.ok) {
// //         closeModal(document.getElementById("modal-youtube"));
// //         location.reload();
// //     } else {
// //         console.error("Ошибка при сохранении YouTube-блока");
// //     }
// // });

// console.log("YouTube widget script loaded");

// document.addEventListener('DOMContentLoaded', () => {
//   const btnSave = document.getElementById('save-block');
//   const inputUrl = document.getElementById('youtube-link-input');
//   const inputBlockId = document.getElementById('block-id');

//   btnSave.addEventListener('click', async () => {
//     const url = inputUrl.value.trim();
//     const blockId = inputBlockId.value || null;

//     if (!url) {
//       showNotification('Введите ссылку на YouTube');
//       return;
//     }
//     console.log("Saving YouTube block with URL:", url, "and block ID:", blockId);

//     try {
//       const response = await fetch('/mixlink/save_youtube_block', {
//         method: 'POST',
//         headers: { 'Content-Type': 'application/json' },
//         body: JSON.stringify({ url, block_id: blockId })
//       });

//       if (!response.ok) {
//         const err = await response.text();
//         throw new Error(err || 'Ошибка на сервере');
//       }

//       // — ВОТ ОНО: обновляем страницу после успешного сохранения
//       window.location.reload();
//     } catch (e) {
//       console.error('Save error:', e);
//       showNotification('Не удалось сохранить: ' + e.message);
//     }
//   });
// });









document.addEventListener("DOMContentLoaded", function () {
    const widgets = document.querySelectorAll(".widget[data-type='youtube'][data-id]");

    // Открытие модального окна при клике на виджет
    widgets.forEach(widget => {
        widget.addEventListener("click", function () {
            const widgetType = this.dataset.type;
            document.querySelectorAll(".modal-wrapper.active").forEach(m => m.classList.remove("active"));
            const modal = document.getElementById(`modal-${widgetType}`);
            if (!modal) return;
            openModal(modal);

            const existingUrl = this.dataset.url || "";
            const existingId = this.dataset.id || "";
            const inputField = document.getElementById("youtube-link-input");
            const blockIdField = document.getElementById("block-id");

            inputField.value = existingUrl;
            blockIdField.value = existingId;
            inputField.dispatchEvent(new Event("input"));
        });
    });

    // Закрытие модальных окон
    document.querySelectorAll(".close-modal-button").forEach(btn =>
        btn.addEventListener("click", () => closeModal(btn.closest(".modal-wrapper")))
    );
    document.querySelectorAll(".modal-wrapper").forEach(modal =>
        modal.addEventListener("click", e => {
            if (e.target === modal) closeModal(modal);
        })
    );

    // Логика превью YouTube
    const input = document.getElementById("youtube-link-input");
    const thumbnail = document.getElementById("youtube-thumbnail");
    const link = document.getElementById("youtube-link");
    const preview = document.getElementById("youtube-preview");
    const bg = document.getElementById("youtube-bg");

    input.addEventListener("input", () => {
        const url = input.value.trim();
        const videoId = extractYouTubeID(url);

        if (videoId) {
            const videoUrl = `https://www.youtube.com/watch?v=${videoId}`;
            const imgUrl = `https://img.youtube.com/vi/${videoId}/hqdefault.jpg`;

            link.href = videoUrl;
            link.classList.remove("disabled");
            link.setAttribute("target", "_blank");

            thumbnail.style.backgroundImage = "none";
            thumbnail.style.display = "none";

            const img = new Image();
            img.crossOrigin = "anonymous";
            img.src = imgUrl;

            img.onload = () => {
                thumbnail.style.backgroundImage = `url(${imgUrl})`;
                thumbnail.style.display = "block";
                preview.querySelector(".youtube-placeholder").style.display = "none";
            };
        } else {
            resetYouTubePreview();
        }
    });

    link.addEventListener("click", (e) => {
        if (!link.href || link.classList.contains("disabled")) {
            e.preventDefault();
        }
    });

    // Логика сохранения
    const btnSave = document.getElementById("save-block");
    const inputUrl = document.getElementById("youtube-link-input");
    const inputBlockId = document.getElementById("block-id");

    btnSave.addEventListener("click", async () => {
        const url = inputUrl.value.trim();
        const blockId = inputBlockId.value || null;

        if (!url) {
            showNotification("Введите ссылку на YouTube");
            return;
        }

        try {
            const response = await fetch("/api/save_youtube_block", { // Убедитесь, что это правильный endpoint
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ url, block_id: blockId })
            });

            if (!response.ok) {
                const err = await response.text();
                throw new Error(err || "Ошибка на сервере");
            }

            closeModal(document.getElementById("modal-youtube"));
            window.location.reload();
        } catch (e) {
            console.error("Ошибка сохранения:", e);
            showNotification("Не удалось сохранить: " + e.message);
        }
    });

    // Вспомогательные функции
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
        modal.classList.remove("active");
        setTimeout(() => {
            if (document.querySelectorAll(".modal-wrapper.active").length === 0) {
                document.body.classList.remove("modal-open");
                document.body.style.overflow = "auto";
            }
        }, 100);
    }

    function resetYouTubePreview() {
        link.removeAttribute("href");
        link.removeAttribute("target");
        link.classList.add("disabled");

        thumbnail.style.backgroundImage = "none";
        thumbnail.style.display = "none";

        preview.querySelector(".youtube-placeholder").style.display = "flex";
        bg.style.background = "none";
    }

    resetYouTubePreview();
});