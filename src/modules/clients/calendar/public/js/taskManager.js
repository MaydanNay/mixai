let tasksByDate = {};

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
        renderAllTasks();
        generateWeekDays(new Date());
    } catch (error) {
        console.error('Ошибка при загрузке задач', error);
    }
}


async function saveTask() {
    const title = document.getElementById('taskTitle').value.trim();
    const description = document.getElementById('taskDescription').value.trim();
    const startDate = document.getElementById('taskStartDate').value.trim();
    const endDate = document.getElementById('taskEndDate').value.trim();
    const startTime = document.getElementById('taskStartTime').value.trim();
    const endTime = document.getElementById('taskEndTime').value.trim();

    if (!title || !startDate || !startTime) {
        showNotification("Заполните обязательные поля: название, дата начала и время начала.");
        return;
    }
    if (endDate && endDate < startDate) {
        showNotification("Дата окончания должна быть ≥ даты начала");
        return;
    }
    if (endTime && startDate === endDate && endTime < startTime) {
        showNotification("Время окончания должно быть ≥ времени начала");
        return;
    }

    const task = {
        title,
        description,
        start_date: startDate,
        end_date: endDate || null,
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
    } catch (error) {
        showNotification('Ошибка при сохранении задачи');
    }
}


async function editTask(date, index) {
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
    const oldBtn = document.getElementById('saveButton');
    const newBtn = oldBtn.cloneNode();
    oldBtn.replaceWith(newBtn);
    newBtn.onclick = async () => {
        const startDate = document.getElementById('taskStartDate').value;
        const endDate = document.getElementById('taskEndDate').value;
        if (endDate && endDate < startDate) {
            showNotification("Дата окончания должна быть ≥ даты начала");
            return;
        }

        const updatedTask = {
            title: document.getElementById('taskTitle').value.trim(),
            description: document.getElementById('taskDescription').value.trim(),
            // start_date: task.start_date.split('.').reverse().join('-'),
            // end_date: task.end_date ? task.end_date.split('.').reverse().join('-') : null,
            start_date: startDate,
            end_date: endDate || null,
            // start_time: task.start_time.split(' – ')[0],
            // end_time: task.end_time.split(' – ')[1] || null,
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
        } catch (error) {
            showNotification('Ошибка при обновлении задачи');
        }
    };
}


async function deleteTask(date, index) {
    const task = tasksByDate[date][index];
    try {
        const response = await fetch(`/calendar/tasks/${task.task_id}`, {
            method: 'DELETE',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include'
        });
        if (!response.ok) throw new Error();
        await loadTasks();
    } catch (error) {
        showNotification('Ошибка при удалении задачи');
        console.error(error);
    }
}