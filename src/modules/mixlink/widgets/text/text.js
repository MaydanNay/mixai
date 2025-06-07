// document.addEventListener("DOMContentLoaded", function () {
//     // === Элементы превью ===
//     const titleInput = document.getElementById("block-title");
//     const descriptionInput = document.getElementById("block-description");
//     const previewTitle = document.querySelector("#text-preview .text-title");
//     const previewDescription = document.querySelector("#text-preview .text-description");
//     const previewBlock = document.querySelector("#text-preview");
//     const textInput = document.getElementById("text-input");
//     const textPreview = document.getElementById("text-preview");

//     // === Обновление заголовка и описания ===
//     function updatePreview() {
//         previewTitle.innerHTML = titleInput.value.trim() || "Придумай заголовок";
//         previewDescription.innerHTML = (descriptionInput.value.trim() || "Содержание")
//         .replace(/\n/g, "<br>")
//         .replace(/ /g, "&nbsp;");
//     }

//     titleInput?.addEventListener("input", updatePreview);
//     descriptionInput?.addEventListener("input", updatePreview);
//     updatePreview();

//     // === Обновление контента виджета "Текст" ===
//     textInput?.addEventListener("input", () => {
//         textPreview.innerHTML = textInput.value    
//     });

//     // === Кнопки смены размера ===
//     const sizeButtons = document.querySelectorAll('.size-button');
//     sizeButtons.forEach(button => {
//         button.addEventListener('click', () => {
//             sizeButtons.forEach(btn => btn.classList.remove('active'));
//             button.classList.add('active');

//             const size = button.dataset.size;
//             previewBlock.classList.remove('small', 'large');
//             previewBlock.classList.add(size);
//         });
//     });
//     previewBlock.classList.add('large'); // по умолчанию

//     // === Выравнивание текста ===
//     const textAlignButtons = document.querySelectorAll(".text-align");
//     textAlignButtons.forEach(button => {
//         button.addEventListener("click", () => {
//             const align = button.dataset.align;
//             textAlignButtons.forEach(btn => btn.classList.remove('active'));
//             button.classList.add('active');

//             previewTitle.style.textAlign = align;
//             previewDescription.style.textAlign = align;
//             textPreview.style.textAlign = align;
//         });
//     });

//     // Устанавливаем выравнивание по левому краю по умолчанию при открытии
//     function setLeftAlignDefault() {
//         const leftAlignButton = document.querySelector('.text-align[data-align="left"]');
//         if (leftAlignButton) {
//             textAlignButtons.forEach(btn => btn.classList.remove('active'));
//             leftAlignButton.classList.add('active');
//             previewTitle.style.textAlign = "left";
//             previewDescription.style.textAlign = "left";
//             textPreview.style.textAlign = "left";
//         }
//     }

//     // === Сохранение текстового блока ===
//     const saveButton = document.getElementById("save-block");
//     saveButton.addEventListener("click", async () => {
//         const title = titleInput.value.trim();
//         const description = descriptionInput.value.trim();
//         const align = document.querySelector(".text-align.active")?.dataset.align || "left";
//         const size = document.querySelector(".size-button.active")?.dataset.size || "large";
//         const blockId = document.getElementById("block-id").value;

//         const formData = new FormData();
//         formData.append("block_type", "text");
//         formData.append("title", title);
//         formData.append("description", description);
//         formData.append("align", align);
//         formData.append("size", size);
//         formData.append("block_id", blockId);

//         try {
//             const response = await fetch("/mixlink/save_text_block", {
//                 method: "POST",
//                 body: formData
//             });
//             if (response.ok) {
//                 closeModal(document.getElementById("modal-text"));
//                 location.reload();
//             } else {
//                 console.error("Ошибка при сохранении блока");
//             }
//         } catch (error) {
//             console.error("Ошибка при отправке запроса:", error);
//         }
//     });

//     // === Удаление текстового блока ===
//     const deleteButton = document.getElementById("delete-block");
//     deleteButton.addEventListener("click", async () => {
//         const blockId = document.getElementById("block-id").value;
//         if (!blockId) return;

//         try {
//             const response = await fetch(`/mixlink/delete_text_block?id=${blockId}`, {
//                 method: "DELETE"
//             });
//             if (response.ok) {
//                 closeModal(document.getElementById("modal-text"));
//                 location.reload();
//             } else {
//                 console.error("Ошибка при удалении блока");
//             }
//         } catch (error) {
//             console.error("Ошибка при отправке запроса:", error);
//         }
//     });

//     // === Модалки ===
//     const widgets = document.querySelectorAll(".widget");
//     widgets.forEach(widget => {
//         widget.addEventListener("click", function () {
//             const widgetType = this.getAttribute("data-type");
//             const blockId = this.getAttribute("data-id");

//             document.querySelectorAll(".modal-wrapper").forEach(modal => {
//                 modal.classList.remove("active");
//             });

//             const modalToShow = document.getElementById(`modal-${widgetType}`);
//             if (modalToShow) {
//                 openModal(modalToShow);
//                 if (blockId) {
//                     document.getElementById("block-id").value = blockId;
//                     titleInput.value = this.querySelector(".text-title")?.textContent || "";
//                     descriptionInput.value = this.querySelector(".text-description")?.textContent || "";
//                     updatePreview();
//                     deleteButton.style.display = "block";
//                 } else {
//                     // Устанавливаем выравнивание по левому краю при создании нового блока
//                     setLeftAlignDefault();
//                     document.getElementById("block-id").value = "";
//                     titleInput.value = "";
//                     descriptionInput.value = "";
//                     updatePreview();
//                     deleteButton.style.display = "none";
//                 }
//             }
//         });
//     });

//     // const widgets = document.querySelectorAll(".widget");
//     // widgets.forEach(widget => {
//     //     widget.addEventListener("click", function () {
//     //         const widgetType = this.getAttribute("data-type");

//     //         document.querySelectorAll(".modal-wrapper").forEach(modal => {
//     //             modal.classList.remove("active");
//     //         });

//     //         const modalToShow = document.getElementById(`modal-${widgetType}`);
//     //         if (modalToShow) openModal(modalToShow);
//     //     });
//     // });
    
//     document.querySelectorAll(".close-modal-button").forEach(button => {
//         button.addEventListener("click", function () {
//             const modal = this.closest(".modal-wrapper");
//             if (modal) closeModal(modal);
//         });
//     });

//     document.querySelectorAll(".modal-wrapper").forEach(modal => {
//         modal.addEventListener("click", function (event) {
//             if (event.target === modal) closeModal(modal);
//         });
//         modal.classList.remove("active");
//     });
//     // Инициализация выравнивания по левому краю при загрузке
//     setLeftAlignDefault();
// });

// // === Вспомогательные функции ===
// function openModal(modal) {
//     modal.classList.add("active");
//     document.body.classList.add("modal-open");
// }

// function closeModal(modal) {
//     modal.classList.remove("active");
//     setTimeout(() => {
//         if (document.querySelectorAll(".modal-wrapper.active").length === 0) {
//             document.body.classList.remove("modal-open");
//             document.body.style.overflow = "auto";
//         }
//     }, 100);
// }

// function toggleStyle(el, property, onValue, offValue) {
//     el.style[property] = el.style[property] === onValue ? offValue : onValue;
// }











document.addEventListener("DOMContentLoaded", function () {
    // === Элементы превью ===
    const titleInput = document.getElementById("block-title");
    const descriptionInput = document.getElementById("block-description");
    const previewTitle = document.querySelector("#text-preview .text-title");
    const previewDescription = document.querySelector("#text-preview .text-description");
    const previewBlock = document.querySelector("#text-preview");
    const textInput = document.getElementById("text-input");
    const textPreview = document.getElementById("text-preview");

    // === Обновление заголовка и описания ===
    function updatePreview() {
        previewTitle.innerHTML = titleInput.value.trim() || "Придумай заголовок";
        previewDescription.innerHTML = (descriptionInput.value.trim() || "Содержание")
        .replace(/\n/g, "<br>")
        .replace(/ /g, "&nbsp;");
    }

    titleInput?.addEventListener("input", updatePreview);
    descriptionInput?.addEventListener("input", updatePreview);
    updatePreview();

    // === Обновление контента виджета "Текст" ===
    textInput?.addEventListener("input", () => {
        textPreview.innerHTML = textInput.value    
    });

    // === Кнопки смены размера ===
    const sizeButtons = document.querySelectorAll('.size-button');
    sizeButtons.forEach(button => {
        button.addEventListener('click', () => {
            sizeButtons.forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');

            const size = button.dataset.size;
            previewBlock.classList.remove('small', 'large');
            previewBlock.classList.add(size);
        });
    });
    previewBlock.classList.add('large'); // по умолчанию

    // === Выравнивание текста ===
    const textAlignButtons = document.querySelectorAll(".text-align");
    textAlignButtons.forEach(button => {
        button.addEventListener("click", () => {
            const align = button.dataset.align;
            textAlignButtons.forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');

            previewTitle.style.textAlign = align;
            previewDescription.style.textAlign = align;
            textPreview.style.textAlign = align;
        });
    });

    // === Модалки ===
    const widgets = document.querySelectorAll(".widget");
    widgets.forEach(widget => {
        widget.addEventListener("click", function () {
            const widgetType = this.getAttribute("data-type");

            document.querySelectorAll(".modal-wrapper").forEach(modal => {
                modal.classList.remove("active");
            });

            const modalToShow = document.getElementById(`modal-${widgetType}`);
            if (modalToShow) openModal(modalToShow);
        });
    });

    document.querySelectorAll(".close-modal-button").forEach(button => {
        button.addEventListener("click", function () {
            const modal = this.closest(".modal-wrapper");
            if (modal) closeModal(modal);
        });
    });

    document.querySelectorAll(".modal-wrapper").forEach(modal => {
        modal.addEventListener("click", function (event) {
            if (event.target === modal) closeModal(modal);
        });
        modal.classList.remove("active");
    });
});

// === Вспомогательные функции ===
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

function toggleStyle(el, property, onValue, offValue) {
    el.style[property] = el.style[property] === onValue ? offValue : onValue;
}
