// src/modules/clients/calendar/public/js/taskManager.js

const addTaskModal = document.getElementById('addTaskModal');
let tasksByDate = {};

(function () {
    try {
        const el = document.getElementById('initial-data');
        if (el && el.textContent) {
            const parsed = JSON.parse(el.textContent);
            window.__initialCalendarTasks = Array.isArray(parsed.tasks) ? parsed.tasks : [];
        } else {
            window.__initialCalendarTasks = [];
        }
    } catch (e) {
        console.error('Cannot parse initial-data for calendar', e);
        window.__initialCalendarTasks = [];
    }
})();


function toIsoDate(localDateStr) {
    if (/^\d{2}\.\d{2}\.\d{4}$/.test(localDateStr)) {
        const [day, month, year] = localDateStr.split('.');
        return `${year}-${month}-${day}`;
    }
    return localDateStr;
}

// Формат даты: "YYYY-MM-DD" → "DD.MM.YYYY"
function isoToLocal(iso) {
    const [year, month, day] = iso.split('-');
    return `${day}.${month}.${year}`;
}

async function loadTasks() {
    try {
        let tasks = [];
        if (window.__initialCalendarTasks && window.__initialCalendarTasks.length) {
            tasks = window.__initialCalendarTasks;
            window.__initialCalendarTasks = [];
        } else {
            const response = await fetch('/calendar/tasks', { credentials: 'include' });
            if (!response.ok) throw new Error('Failed to load tasks');
            tasks = await response.json();
        }

        // Построение tasksByDate
        tasksByDate = {};
        tasks.forEach(task => {
            const key = task.start_date.split('-').reverse().join('.');
            if (!tasksByDate[key]) tasksByDate[key] = [];

            tasksByDate[key].push({
                task_id: task.task_id,
                title: task.title,
                description: task.description,
                start_date: task.start_date,
                end_date: task.end_date,
                start_time: task.start_time,
                end_time: task.end_time,
                status: task.status,
                expanded: false
            });
        });

        const prevSelected = document.querySelector('.selected-date')?.dataset?.date || null;
                
        // --- Рендерим календарь для текущей показанной даты (если нет — используем сегодня) ---
        const displayDate = window.currentCalendarDate ? new Date(window.currentCalendarDate) : new Date();
        if (window.isWeekView === false) {
            renderMonthDays(displayDate);
        } else {
            generateWeekDays(displayDate);
        }
        
        // Восстановим выделенную дату (если была)
        if (prevSelected) {
            setTimeout(() => handleDateClick(prevSelected), 0);
        }
    } catch (error) {
        console.error('Ошибка при загрузке задач', error);
    }
}


async function saveTask() {
    const title = document.getElementById('taskTitle').value.trim();
    const description = document.getElementById('taskDescription').value.trim();
    const startTime = document.getElementById('taskStartTime').value.trim();
    const endTime = document.getElementById('taskEndTime').value.trim();
    const rawStart = document.getElementById('taskStartDate').value.trim();
    const rawEnd = document.getElementById('taskEndDate').value.trim();

    if (!title || !rawStart || !startTime) {
        showNotification("Заполните обязательные поля: название, дата начала и время начала.");
        return;
    }
    if (rawEnd && rawEnd < rawStart) {
        showNotification("Дата окончания должна быть ≥ даты начала");
        return;
    }
    if (endTime && rawStart === rawEnd && endTime < startTime) {
        showNotification("Время окончания должно быть ≥ времени начала");
        return;
    }

    const isoStart = toIsoDate(rawStart);
    const isoEnd = rawEnd ? toIsoDate(rawEnd) : null;

    // --- Обновим глобальную дату на дату создаваемой задачи, чтобы после loadTasks() календарь показал её ---
    if (/^\d{4}-\d{2}-\d{2}$/.test(isoStart)) {
        const [y, m, d] = isoStart.split('-').map(Number);
        window.currentCalendarDate = new Date(y, m - 1, d);
    } else {
        window.currentCalendarDate = new Date();
    }

    const task = {
        title,
        description,
        start_date: isoStart,
        end_date: isoEnd || null,
        start_time: startTime,
        end_time: endTime || null,
        status: 'none'
    };

    LoadingOverlay.show(addTaskModal);

    try {
        const response = await fetch('/calendar/tasks', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include',
            body: JSON.stringify(task)
        });
        if (!response.ok) {
            const err = await response.json();
            console.error('Validation failed:', err);
            throw new Error('Validation');
        }
        closeAddTaskModal();
        await loadTasks();
        showNotification("Задача добавлена!");
    } catch (error) {
        showNotification('Ошибка при сохранении задачи');
    } finally {    
        LoadingOverlay.hide(addTaskModal);
    }
}


async function editTask(date, index) {
    const task = tasksByDate[date][index];
    openAddTaskModal();

    document.getElementById('taskTitle').value = task.title;
    document.getElementById('taskDescription').value = task.description || '';
    document.getElementById('taskStartDate').value = isoToLocal(task.start_date);
    document.getElementById('taskEndDate').value = task.end_date ? isoToLocal(task.end_date) : '';
    document.getElementById('taskStartTime').value = task.start_time;
    document.getElementById('taskEndTime').value = task.end_time || '';

    // Подписываем кнопку «Сохранить» на обновление
    const saveBtn = document.getElementById('saveButton');
    saveBtn.onclick = async () => {
        const rawStart = document.getElementById('taskStartDate').value.trim();
        const rawEnd = document.getElementById('taskEndDate').value.trim();
        if (rawEnd && rawEnd < rawStart) {
            showNotification("Дата окончания должна быть ≥ даты начала");
            return;
        }

        const isoStart = toIsoDate(rawStart);
        const isoEnd = rawEnd ? toIsoDate(rawEnd) : null;
        const updatedTask = {
            title: document.getElementById('taskTitle').value.trim(),
            description: document.getElementById('taskDescription').value.trim(),
            start_date: isoStart,
            end_date: isoEnd || null,
            start_time: document.getElementById('taskStartTime').value,
            end_time: document.getElementById('taskEndTime').value || null,
            status: task.status
        };

        LoadingOverlay.show(addTaskModal);

        try {
            const response = await fetch(`/calendar/tasks/${task.task_id}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                credentials: 'include',
                body: JSON.stringify(updatedTask)
            });
            if (!response.ok) throw new Error('Failed to update task');
            closeAddTaskModal();
            await loadTasks();
            showNotification("Задача изменена!");
        } catch (error) {
            showNotification('Ошибка при обновлении задачи');
        } finally {    
            LoadingOverlay.hide(addTaskModal);
        }
    };
}


async function deleteTask(date, index) {
    if (!confirm("Удалить эту задачу?")) return;
    LoadingOverlay.show();

    const task = tasksByDate[date][index];
    try {
        const response = await fetch(`/calendar/tasks/${task.task_id}`, {
            method: 'DELETE',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include'
        });
        if (!response.ok) throw new Error();
        await loadTasks();

        showNotification("Задача удалена!");

    } catch (error) {
        showNotification('Ошибка при удалении задачи');
        console.error(error);
    } finally {    
        LoadingOverlay.hide();
    }
}