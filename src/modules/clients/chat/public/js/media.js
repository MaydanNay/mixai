import { fileIcons } from '/chat/js/fileIcons.js';

// Массив для хранения пока что прикреплённых к отправке файлов
export let attachedFiles = [];

// Галерея модального просмотра
export function openMediaModal(gallery, currentIndex) {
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
    } else if (fileData.type === "application/pdf") {
        mediaEl = document.createElement("iframe");
        mediaEl.src = fileData.url;
        mediaEl.style.width = "80%";
        mediaEl.style.height = "80%";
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

// Очистка массива прикреплённых файлов
export function clearAttachedPreviews() {
    try { attachedFiles.length = 0; } catch(e) {}
    const container = document.getElementById("attached-media-container");
    if (container) container.innerHTML = "";
}

// Превью прикреплённых файлов
export function renderAttachedPreviews() {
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
            el.className = "file-preview";
            el.style.display = "flex";
            el.style.alignItems = "center";
            el.style.cursor = "pointer";
            el.onclick = () => window.open(f.url, "_blank");

            // Узнаём расширение из названии файла
            const ext = (f.name || "").split(".").pop().toLowerCase();
            const iconSrc = fileIcons[ext] || fileIcons.default;
            const icon = document.createElement("img");
            icon.src = iconSrc;
            icon.style.width = "25px";
            icon.style.height = "25px";
            icon.style.marginRight = "8px";

            const label = document.createElement("span");
            label.textContent = f.name || "Файл";
            label.style.color = "#fff";
            label.style.fontSize = "12px";
            
            el.appendChild(icon);
            el.appendChild(label);
        }
        
        // Кнопка удаления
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
            attachedFiles.splice(i, 1);
            renderAttachedPreviews();
        };
        wr.appendChild(el);
        wr.appendChild(btn);
        container.appendChild(wr);
    });
}

// Функция для загрузки прикреплённых файлов и получения их URL
export async function uploadAttachments(files) {
    LoadingOverlay.show();
    const uploaded = [];
    try {
        await Promise.all(files.map(async ({ file, name }) => {
            try {
                const formData = new FormData();
                formData.append("file", file, name);
                const resp = await fetch("/api/upload_attachment", {
                    method: "POST",
                    body: formData
                });
                if (!resp.ok) throw new Error("Ошибка загрузки файла");
                const data = await resp.json();
                uploaded.push({
                    url: data.url,
                    name: data.name || name || data.url.split('/').pop()
                });
            } catch (e) {
                console.error(e);
            }
        }));
        return uploaded;
    } finally {
        LoadingOverlay.hide();
    }
}

// Вспомогательная функция для валидации и загрузки превью
function handleFiles(files, containerForOverlay) {
    const maxSize = 100 * 1024 * 1024;
    const oversized = files.filter(f => f.size > maxSize);
    if (oversized.length) {
        showNotification(`Файлы не могут превышать 100 МБ: ${oversized.map(f => f.name).join(", ")}`);
        return;
    }
    if (files.length + attachedFiles.length > 10) {
        showNotification("Нельзя прикрепить больше 10 файлов за раз!");
        return;
    }

    LoadingOverlay.show(containerForOverlay || document.body);

    let loadedCount = 0;
    files.forEach(file => {
        const reader = new FileReader();
        reader.onload = () => {
            attachedFiles.push({
                file,
                type: file.type,
                url: reader.result,
                name: file.name
            });
            renderAttachedPreviews();

            loadedCount++;
            if (loadedCount === files.length) {
                LoadingOverlay.hide(containerForOverlay || document.body);
            }
        };
        reader.readAsDataURL(file);
    });
}

// Функция навешивает слушатели
export function initMediaDOM() {
    const attachBtn = document.querySelector(".attach-button");
    if (attachBtn) {
        attachBtn.addEventListener("click", () => {
            const inp = document.createElement("input");
            inp.type = "file";
            inp.accept = "image/*,video/*,audio/*,.pdf,.doc,.docx,.txt,.xlsx,.xls,.ppt,.pptx";
            inp.multiple = true;
            inp.onchange = ev => {
                const files = Array.from(ev.target.files);
                handleFiles(files);
            };
            inp.click();
        });
    }

    // Зона перетаскивания - весь контейнер ввода
    const dropZone = document.querySelector('.chat-input-container');
    if (!dropZone) return;

    // Отменяем браузерные действия
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(evt =>
        dropZone.addEventListener(evt, e => {
            e.preventDefault();
            e.stopPropagation();
        })
    );

    // Визуальный фидбэк
    dropZone.addEventListener('dragover', () => {
        dropZone.classList.add('drag-over');
    });
    ['dragleave','drop'].forEach(evt => {
        dropZone.addEventListener(evt, () => {
            dropZone.classList.remove('drag-over');
        });
    });

    // Обработка упавших файлов
    dropZone.addEventListener('drop', ev => {
        const files = Array.from(ev.dataTransfer.files);
        handleFiles(files, dropZone);
    });
}