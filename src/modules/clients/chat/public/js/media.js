// export function openMediaModal(gallery, currentIndex) {
//     let modal = document.getElementById("media-modal");
//     if (!modal) {
//         modal = document.createElement("div");
//         modal.id = "media-modal";
//         modal.style.position = "fixed";
//         modal.style.top = "0";
//         modal.style.left = "0";
//         modal.style.width = "100%";
//         modal.style.height = "100%";
//         modal.style.backgroundColor = "rgba(0,0,0,0.8)";
//         modal.style.display = "flex";
//         modal.style.alignItems = "center";
//         modal.style.justifyContent = "center";
//         modal.style.zIndex = "10000";
//         document.body.appendChild(modal);
//         modal.addEventListener("click", function () {
//             modal.style.display = "none";
//         });
//     } else {
//         modal.innerHTML = "";
//         modal.style.display = "flex";
//     }

//     const mediaContainer = document.createElement("div");
//     mediaContainer.style.position = "relative";

//     const fileData = gallery[currentIndex];
//     let media;
//     if (fileData.type.startsWith("image")) {
//         media = document.createElement("img");
//         media.src = fileData.url;
//         media.style.maxWidth = "80%";
//         media.style.maxHeight = "80%";
//     } else {
//         media = document.createElement("video");
//         media.src = fileData.url;
//         media.controls = true;
//         media.style.maxWidth = "90%";
//         media.style.maxHeight = "90%";
//     }
//     mediaContainer.appendChild(media);
//     modal.appendChild(mediaContainer);

//     // Если в галерее больше одного файла, добавляем кнопки для навигации
//     if (gallery.length > 1) {
//         const leftArrow = document.createElement("button");
//         leftArrow.textContent = "<";
//         leftArrow.style.position = "absolute";
//         leftArrow.style.left = "10px";
//         leftArrow.style.top = "50%";
//         leftArrow.style.transform = "translateY(-50%)";
//         leftArrow.style.fontSize = "2em";
//         leftArrow.style.background = "none";
//         leftArrow.style.border = "none";
//         leftArrow.style.color = "#fff";
//         leftArrow.style.cursor = "pointer";
//         leftArrow.addEventListener("click", function (e) {
//             e.stopPropagation();
//             let newIndex = currentIndex - 1;
//             if (newIndex < 0) newIndex = gallery.length - 1;
//             openMediaModal(gallery, newIndex);
//         });
//         modal.appendChild(leftArrow);

//         const rightArrow = document.createElement("button");
//         rightArrow.textContent = ">";
//         rightArrow.style.position = "absolute";
//         rightArrow.style.right = "10px";
//         rightArrow.style.top = "50%";
//         rightArrow.style.transform = "translateY(-50%)";
//         rightArrow.style.fontSize = "2em";
//         rightArrow.style.background = "none";
//         rightArrow.style.border = "none";
//         rightArrow.style.color = "#fff";
//         rightArrow.style.cursor = "pointer";
//         rightArrow.addEventListener("click", function (e) {
//             e.stopPropagation();
//             let newIndex = currentIndex + 1;
//             if (newIndex >= gallery.length) newIndex = 0;
//             openMediaModal(gallery, newIndex);
//         });
//         modal.appendChild(rightArrow);
//     }

//     // Предотвращаем закрытие модального окна при клике по контейнеру с медиа
//     mediaContainer.addEventListener("click", function (e) {
//         e.stopPropagation();
//     });
// }





// Галерея модального просмотра
function openMediaModal(gallery, currentIndex) {
    let modal = document.getElementById("media-modal");
    if (!modal) {
        modal = document.createElement("div");
        modal.id = "media-modal";
        Object.assign(modal.style, {
            position: "fixed",
            top: 0,
            left: 0,
            width: "100%",
            height: "100%",
            backgroundColor: "rgba(0,0,0,0.8)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 10000
        });
        document.body.appendChild(modal);
    }
    modal.innerHTML = "";
    modal.style.display = "flex";

    // Контейнер для медиа
    const mediaContainer = document.createElement("div");
    mediaContainer.style.position = "relative";
    mediaContainer.style.display = "flex";
    mediaContainer.style.alignItems = "center";
    mediaContainer.style.justifyContent = "center";

    const fileData = gallery[currentIndex];
    let mediaEl;
    if (fileData.type.startsWith("image")) {
        mediaEl = document.createElement("img");
        mediaEl.src = fileData.url;
        mediaEl.style.maxWidth = "80%";
        mediaEl.style.maxHeight = "80%";
        mediaEl.style.margin = "auto";
        mediaEl.style.display = "block";
    } else if (fileData.type.startsWith("video")) {
        mediaEl = document.createElement("video");
        mediaEl.src = fileData.url;
        mediaEl.controls = true;
        mediaEl.style.maxWidth = "90%";
        mediaEl.style.maxHeight = "90%";
        mediaEl.style.margin = "auto";
        mediaEl.style.display = "block";
    } else if (fileData.type.startsWith("audio")) {
        mediaEl = document.createElement("audio");
        mediaEl.src = fileData.url;
        mediaEl.controls = true;
        mediaEl.style.maxWidth = "90%";
        mediaEl.style.margin = "auto";
        mediaEl.style.display = "block";
    } else {
        mediaEl = document.createElement("a");
        mediaEl.href = fileData.url;
        mediaEl.textContent = `Скачать ${fileData.name || "файл"}`;
        mediaEl.style.color = "#fff";
        mediaEl.style.fontSize = "20px";
        mediaEl.target = "_blank";
    }
    mediaContainer.appendChild(mediaEl);
    modal.appendChild(mediaContainer);

    // Кнопка закрытия (крестик)
    const closeBtn = document.createElement("button");
    closeBtn.textContent = "×";
    closeBtn.style.position = "absolute";
    closeBtn.style.top = "10px";
    closeBtn.style.right = "10px";
    closeBtn.style.background = "none";
    closeBtn.style.border = "none";
    closeBtn.style.color = "#fff";
    closeBtn.style.fontSize = "2em";
    closeBtn.style.cursor = "pointer";
    closeBtn.onclick = () => modal.style.display = "none";
    modal.appendChild(closeBtn);

    // Стрелки для перелистывания
    if (gallery.length > 1) {
        const nav = (dir) => {
            let idx = currentIndex + dir;
            if (idx < 0) idx = gallery.length - 1;
            if (idx >= gallery.length) idx = 0;
            openMediaModal(gallery, idx);
        };
        const left = document.createElement("button");
        left.textContent = "<";
        Object.assign(left.style, { 
            position: "absolute", 
            left: "10px", 
            top: "50%", 
            fontSize: "2em",
            background: "none",
            border: "none",
            color: "#fff",
            cursor: "pointer"
        });
        left.onclick = e => { e.stopPropagation(); nav(-1); };
        const right = document.createElement("button");
        right.textContent = ">";
        Object.assign(right.style, {
            position: "absolute",
            right: "10px",
            top: "50%",
            fontSize: "2em",
            background: "none",
            border: "none",
            color: "#fff",
            cursor: "pointer"
        });
        right.onclick = e => { e.stopPropagation(); nav(1); };
        modal.appendChild(left);
        modal.appendChild(right);
    }
    // Предотвращаем закрытие при клике на медиа
    mediaContainer.onclick = (e) => e.stopPropagation();

    // Закрытие при клике на фон
    modal.onclick = () => modal.style.display = "none";
}

// Превью прикреплённых файлов
function renderAttachedPreviews() {
    const container = document.getElementById("attached-media-container");
    container.innerHTML = "";
    attachedFiles.forEach((f, i) => {
        const wr = document.createElement("div");
        wr.style.position = "relative";
        let el;
        if (f.type.startsWith("image")) {
            el = document.createElement("img");
            el.src = f.url;
            el.style.maxWidth = "50px";
            el.style.maxHeight = "50px";
            el.style.borderRadius = "10px";
            el.style.cursor = "pointer";
            el.onclick = () => openMediaModal(attachedFiles, i);
        } else if (f.type.startsWith("video")) {
            el = document.createElement("video");
            el.src = f.url;
            el.style.maxWidth = "50px";
            el.style.maxHeight = "50px";
            el.style.borderRadius = "10px";
            el.controls = true;
            el.style.cursor = "pointer";
            el.onclick = () => openMediaModal(attachedFiles, i);
        } else if (f.type.startsWith("audio")) {
            el = document.createElement("div");
            el.textContent = f.name || "Аудио";
            el.style.maxWidth = "50px";
            el.style.maxHeight = "50px";
            el.style.borderRadius = "10px";
            el.style.background = "#ddd";
            el.style.display = "flex";
            el.style.alignItems = "center";
            el.style.justifyContent = "center";
            el.style.fontSize = "12px";
            el.style.cursor = "pointer";
            el.onclick = () => openMediaModal(attachedFiles, i);
        } else {
            el = document.createElement("div");
            el.textContent = f.name || "Файл";
            el.style.maxWidth = "50px";
            el.style.maxHeight = "50px";
            el.style.borderRadius = "10px";
            el.style.background = "#ddd";
            el.style.display = "flex";
            el.style.alignItems = "center";
            el.style.justifyContent = "center";
            el.style.fontSize = "12px";
            el.style.cursor = "pointer";
            el.onclick = () => window.open(f.url, "_blank");
        }
        const btn = document.createElement("button");
        btn.textContent = "×";
        btn.classList.add("close-btn");
        Object.assign(btn.style, {
            position: "absolute", top: "-5px", right: "-5px",
            background: "rgba(0,0,0,0.6)", color: "#fff",
            border: "none", cursor: "pointer",
            borderRadius: "50%", width: "20px", height: "20px"
        });
        btn.onclick = () => {
            attachedFiles = attachedFiles.filter((_, idx) => idx !== i);
            renderAttachedPreviews();
        };
        wr.appendChild(el);
        wr.appendChild(btn);
        container.appendChild(wr);
    });
}

// Работа с прикреплёнными файлами
let attachedFiles = [];
document.addEventListener("DOMContentLoaded", () => {
    document.querySelector(".attach-button").addEventListener("click", () => {
        const inp = document.createElement("input");
        inp.type = "file";
        inp.accept = "image/*,video/*,.pdf,.doc,.docx,.txt,.xlsx,.xls,.ppt,.pptx";
        inp.multiple = true;
        inp.onchange = ev => {
            const files = Array.from(ev.target.files);
            const maxSize = 100 * 1024 * 1024;
            const oversizedFiles = files.filter(file => file.size > maxSize);
            
            if (oversizedFiles.length > 0) {
                showNotification(`Файлы не могут превышать 100 МБ: ${oversizedFiles.map(f => f.name).join(', ')}`);
                return;
            }
            if (files.length + attachedFiles.length > 10) {
                showNotification("Нельзя прикрепить больше 10 файлов!");
                return;
            }

            files.forEach(file => {
                const reader = new FileReader();
                reader.onload = () => {
                    attachedFiles.push({ type: file.type, url: reader.result, name: file.name });
                    renderAttachedPreviews();
                };
                reader.readAsDataURL(file);
            });
        };
        inp.click();
    });
    document.querySelector(".send-button").addEventListener("click", sendMessage);
});
