function generateId() {
    return '_' + Math.random().toString(36).substr(2, 9);
}

let stepIndex = 1;
let scriptsData = [];

function addScriptStep(title = `Шаг ${stepIndex}`) {
    const stepId = generateId();
    scriptsData.push({
        id: stepId,
        title,
        isOpen: false,
        isEditing: false,
        activeType: "negative",
        replies: {
            negative: [{
                id: generateId(),
                client: "Мне не интересно",
                agent: "Понимаю вас. Напишу позже, если не возражаете."
            }],
            positive: []
        }
    });
    stepIndex++;
    renderSteps();
}

function renderSteps() {
    const container = document.getElementById("scripts-container");
    container.innerHTML = "";

    scriptsData.forEach((step, index) => {
        const replies = step.replies[step.activeType];
        const stepElem = document.createElement("div");
        stepElem.className = "script-item";
        stepElem.setAttribute("draggable", "true");
        stepElem.dataset.id = step.id;

        stepElem.innerHTML = `
            <div class="script-step-line"></div>
            <span class="script-step-number">${index + 1}</span>

            <div class="script-item-header">
                <div class="script-step-box">
                <span class="drag-handle">⋮⋮</span>
                <textarea
                    class="script-step-title${step.isEditing ? ' editable' : ''}"
                    rows="1"
                    ${step.isEditing ? 'autofocus' : 'readonly'}
                    onchange="updateStepTitle('${step.id}', this.value)"
                    onclick="handleTitleClick(event, '${step.id}')"
                >${step.title}</textarea>
                <div class="task-menu" onclick="toggleMenu(event, '${step.id}')">⋮</div>
                    <div class="task-menu-popup" id="menu-${step.id}">
                        <button class="edit-btn" onclick="openEdit('${step.id}')">
                            <span class="popup-text edit-text">Редактировать</span>
                            <img src="/common/images/edit.svg" alt="edit" class="popup-icon">
                        </button>
                        <button class="delete-btn" onclick="deleteStep('${step.id}')">
                            <span class="popup-text delete-text">Удалить</span>
                            <img src="/common/images/delete.svg" alt="delete" class="popup-icon">
                        </button>
                    </div>
                </div>
            </div>

            <div class="script-step-details" style="${step.isOpen ? '' : 'display: none'}">
                <div class="script-step-actions">
                    <button class="response-button ${step.activeType === 'negative' ? 'active negative' : ''}" onclick="switchType(event, '${step.id}', 'negative')">Отрицательный ответ</button>
                    <button class="response-button ${step.activeType === 'positive' ? 'active positive' : ''}" onclick="switchType(event, '${step.id}', 'positive')">Положительный ответ</button>
                </div>
                <div class="script-dialogs">
                    ${replies.map((r) => `
                        <div class="dialog-box">
                            <div class="dialog-message client ${step.activeType}">
                                <span class="label">Клиент</span>
                                <div class="message-bubble" contenteditable="true" oninput="updateReply('${step.id}', '${r.id}', 'client', this.textContent)">${r.client}</div>
                            </div>
                            <div class="dialog-message agent">
                                <span class="label">AI-агент</span>
                                <div class="message-bubble" contenteditable="true" oninput="updateReply('${step.id}', '${r.id}', 'agent', this.textContent)">${r.agent}</div>
                            </div>
                            <button class="delete-dialog" onclick="deleteReply('${step.id}', '${step.activeType}', '${r.id}')">
                                <img src="/common/images/delete.svg" alt="Удалить">
                            </button>
                        </div>
                    `).join("")}
                    <button class="add-reply-button" onclick="addReply('${step.id}')">+ Добавить ещё ответ</button>
                </div>
            </div>
        `;

        container.appendChild(stepElem);

        const textarea = stepElem.querySelector('.script-step-title');
        autoResize(textarea);
        textarea.addEventListener('input', () => autoResize(textarea));
    });

    initDragAndDrop();
}

function handleTitleClick(event, stepId) {
    event.stopPropagation();
    const step = scriptsData.find(s => s.id === stepId);

    if (!step.isEditing) {
        scriptsData.forEach(s => {
            s.isOpen = false;
            s.isEditing = false;
        });
        step.isOpen = true;
        renderSteps();
    } else {
        const textarea = event.target;
        textarea.focus();
    }
}

function toggleMenu(event, stepId) {
    event.stopPropagation();
    const allItems = document.querySelectorAll(".script-item");
    document.querySelectorAll(".task-menu-popup").forEach(p => p.style.display = "none");
    allItems.forEach(item => item.classList.remove("blurred"));

    const menu = document.getElementById(`menu-${stepId}`);
    const currentItem = menu.closest('.script-item');
    const isVisible = menu.style.display === "flex";

    if (!isVisible) {
        menu.style.display = "flex";
        allItems.forEach(item => {
            if (item !== currentItem) item.classList.add("blurred");
        });
    }
}

function deleteStep(stepId) {
    scriptsData = scriptsData.filter(s => s.id !== stepId);
    renderSteps();
}

function openEdit(stepId) {
    scriptsData.forEach(s => s.isEditing = false);
    const step = scriptsData.find(s => s.id === stepId);
    if (step) {
        step.isEditing = true;
        step.isOpen = true;
        renderSteps();
    }
}

function updateStepTitle(stepId, newTitle) {
    const step = scriptsData.find((s) => s.id === stepId);
    if (step) step.title = newTitle;
}

function switchType(event, stepId, type) {
    event.stopPropagation();
    const step = scriptsData.find((s) => s.id === stepId);
    if (step) {
        step.activeType = type;
        renderSteps();
    }
}

function updateReply(stepId, replyId, field, value) {
    const step = scriptsData.find((s) => s.id === stepId);
    if (!step) return;
    const reply = step.replies[step.activeType].find((r) => r.id === replyId);
    if (reply) reply[field] = value;
}

function deleteReply(stepId, type, replyId) {
    const step = scriptsData.find((s) => s.id === stepId);
    if (!step) return;
    step.replies[type] = step.replies[type].filter((r) => r.id !== replyId);
    renderSteps();
}

function addReply(stepId) {
    const step = scriptsData.find((s) => s.id === stepId);
    if (!step) return;
    step.replies[step.activeType].push({
        id: generateId(),
        client: "Новый вопрос клиента",
        agent: "Ответ AI-агента"
    });
    renderSteps();
}

function autoResize(textarea) {
    const baseHeight = 20;
    textarea.style.height = baseHeight + 'px';
    const needed = textarea.scrollHeight;
    if (needed > baseHeight) {
        textarea.style.height = needed + 'px';
    }
}


function initDragAndDrop() {
    const container = document.getElementById("scripts-container");
    let draggingElem;

    container.querySelectorAll(".script-item").forEach((item) => {
        item.addEventListener("dragstart", (e) => {
            draggingElem = item;
            e.dataTransfer.effectAllowed = "move";
        });

        item.addEventListener("dragover", (e) => {
            e.preventDefault();
            const bounding = item.getBoundingClientRect();
            const offset = bounding.y + bounding.height / 2;

            if (e.clientY - offset > 0) {
                container.insertBefore(draggingElem, item.nextSibling);
            } else {
                container.insertBefore(draggingElem, item);
            }
        });

        item.addEventListener("dragend", () => {
            const newOrder = Array.from(container.children).map(child => child.dataset.id);
            scriptsData.sort((a, b) => newOrder.indexOf(a.id) - newOrder.indexOf(b.id));
            renderSteps(); 
        });
    });
}

document.addEventListener("click", () => {
    document.querySelectorAll(".task-menu-popup").forEach(p => p.style.display = "none");
    document.querySelectorAll(".script-item").forEach(item => item.classList.remove("blurred"));
});


window.addEventListener("DOMContentLoaded", () => {
    console.log("DOMContentLoaded, incoming initialScripts:", initialScripts);
    if (Array.isArray(initialScripts) && initialScripts.length > 0) {
        console.log("Отрисовываем данные из БД");
        scriptsData = initialScripts;
        stepIndex = scriptsData.length + 1;
        renderSteps();
    } else {
        console.log("Используем шаблоны");
        addScriptStep("Приветствие клиента");
        addScriptStep("Узнать имя клиента");
        addScriptStep("Выявление потребности");
    }
});



document.querySelector(".save-script-button").addEventListener("click", async () => {
    try {
        const resp = await fetch("/business/agent/scripts", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(scriptsData)
        });
        if (resp.ok) {
            showNotification("Скрипты сохранены");
        } else {
            const err = await resp.json();
            showNotification("Ошибка: " + (err.detail || resp.statusText));
        }
    } catch (e) {
        console.error(e);
        showNotification("Не удалось сохранить скрипты");
    }
});
