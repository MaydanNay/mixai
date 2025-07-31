const addTaskModal = document.getElementById('addTaskModal');
let tasksByDate = {};

function toIsoDate(localDateStr) {
    if (/^\d{2}\.\d{2}\.\d{4}$/.test(localDateStr)) {
        const [day, month, year] = localDateStr.split('.');
        return `${year}-${month}-${day}`;
    }
    return localDateStr;
}

async function loadTasks() {
    try {
        const response = await fetch('/calendar/tasks', {
            credentials: 'include'
        });
        if (!response.ok) throw new Error('Failed to load tasks');

        const tasks = await response.json();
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
        generateWeekDays(new Date());
    } catch (error) {
        console.error('Ошибка при загрузке задач', error);
    }
}


async function saveTask() {
    LoadingOverlay.show(addTaskModal);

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

    const task = {
        title,
        description,
        start_date: isoStart,
        end_date: isoEnd || null,
        start_time: startTime,
        end_time: endTime || null,
        status: 'none'
    };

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
    LoadingOverlay.show(addTaskModal);
    const task = tasksByDate[date][index];

    // Открываем модалку и заполняем поля
    openAddTaskModal();

    document.getElementById('taskTitle').value = task.title;
    document.getElementById('taskDescription').value = task.description || '';
    document.getElementById('taskStartDate').value = task.start_date;
    document.getElementById('taskEndDate').value = task.end_date || '';
    document.getElementById('taskStartTime').value = task.start_time;
    document.getElementById('taskEndTime').value = task.end_time || '';

    // Подписываем кнопку «Сохранить» на обновление
    // const oldBtn = document.getElementById('saveButton');
    // const newBtn = oldBtn.cloneNode();
    // oldBtn.replaceWith(newBtn);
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
    LoadingOverlay.show(addTaskModal);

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
        LoadingOverlay.hide(addTaskModal);
    }
}