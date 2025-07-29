const tasksByDate = {};

function openAddTaskModal() {
    document.getElementById('addTaskModal').style.display = 'block';
}

function closeAddTaskModal() {
    document.getElementById('addTaskModal').style.display = 'none';
    document.getElementById('taskTitle').value = '';
    document.getElementById('taskDescription').value = '';
    document.getElementById('taskStartDate').value = '';
    document.getElementById('taskEndDate').value = '';
    document.getElementById('taskStartTime').value = '';
    document.getElementById('taskEndTime').value = '';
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

    const task = {
        title,
        description,
        start_date: startDate.split('.').reverse().join('-'), // "DD.MM.YYYY" -> "YYYY-MM-DD"
        end_date: endDate ? endDate.split('.').reverse().join('-') : null,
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
        if (!response.ok) throw new Error();
        closeAddTaskModal();
        loadTasks();
    } catch (error) {
        showNotification('Ошибка при сохранении задачи');
    }
}

function renderAllTasks() {
    const container = document.getElementById('tasksContainer');
    container.innerHTML = '';

    Object.keys(tasksByDate).sort().forEach(date => {
        // Задачи
        tasksByDate[date].forEach((task, index) => {
            const taskEl = document.createElement('div');
            taskEl.className = 'task-item';
            if (task.expanded) taskEl.classList.add('expanded');

            // Статус (кружок)
            const statusEl = document.createElement('div');
            statusEl.className = 'task-status';
            if (task.status === 'done') statusEl.classList.add('done');
            if (task.status === 'expired') statusEl.classList.add('expired');
            statusEl.onclick = e => {
                e.stopPropagation();
                toggleTaskStatus(date, index);
            };

            // Детали задачи
            const detailsEl = document.createElement('div');
            detailsEl.className = 'task-details';

            // Название + время
            const titleEl = document.createElement('div');
            titleEl.className = 'task-title';
            titleEl.textContent = task.title;

            const timeEl = document.createElement('div');
            timeEl.className = 'task-time';
            timeEl.textContent = `${task.start_time} – ${task.end_time || ''}`;

            const titleTimeWrapper = document.createElement('div');
            titleTimeWrapper.className = 'task-title-wrapper';
            titleTimeWrapper.appendChild(titleEl);
            titleTimeWrapper.appendChild(timeEl);
            detailsEl.appendChild(titleTimeWrapper);

            if (task.description) {
                const descriptionEl = document.createElement('div');
                descriptionEl.className = 'task-description';
                descriptionEl.textContent = task.description;
                detailsEl.appendChild(descriptionEl);
            }

            // Вставляем статус и детали в taskEl
            taskEl.appendChild(statusEl);
            taskEl.appendChild(detailsEl);

            // Меню «три точки»
            if (task.expanded) {
                const menuEl = document.createElement('div');
                menuEl.className = 'task-menu';

                const popupEl = document.createElement('div');
                popupEl.className = 'task-menu-popup';
                popupEl.style.display = 'none';

                const editBtn = document.createElement('button');
                editBtn.innerHTML = `<span class="popup-text edit-text">Редактировать</span>
                    <img src="/mixlink/widgets/calendar/images/edit-icon.svg" class="popup-icon">`;
                editBtn.onclick = e => {
                    e.stopPropagation();
                    editTask(date, index);
                };

                const deleteBtn = document.createElement('button');
                deleteBtn.innerHTML = `<span class="popup-text delete-text">Удалить</span>
                    <img src="/mixlink/widgets/calendar/images/delete-icon.svg" class="popup-icon">`;
                deleteBtn.onclick = e => {
                    e.stopPropagation();
                    deleteTask(date, index);
                };

                popupEl.appendChild(editBtn);
                popupEl.appendChild(deleteBtn);
                document.body.appendChild(popupEl);

                menuEl.onclick = e => {
                    e.stopPropagation();
                    const isVisible = popupEl.style.display === 'block';

                    // Закрываем все попапы и снимаем все размытия
                    document.querySelectorAll('.task-menu-popup').forEach(p => {
                        p.style.display = 'none';
                        p.classList.remove('visible');
                    });
                    document.querySelectorAll('.task-item.blurred').forEach(el => {
                        el.classList.remove('blurred');
                    });

                    if (!isVisible) {
                        popupEl.style.display = 'block';
                        popupEl.classList.add('visible');
                        taskEl.classList.add('blurred');

                        const rect = menuEl.getBoundingClientRect();
                        popupEl.style.position = 'absolute';
                        popupEl.style.top = `${window.scrollY + rect.bottom + 4}px`;
                        popupEl.style.left = `${window.scrollX + rect.right - popupEl.offsetWidth}px`;
                    } else {
                        popupEl.style.display = 'none';
                        taskEl.classList.remove('blurred');
                    }
                };
                taskEl.appendChild(menuEl);
            }

            // 4) Клик по задаче — разворот/сворачивание
            taskEl.onclick = e => {
                if (e.target.closest('.task-status') || e.target.closest('.task-menu')) return;
                task.expanded = !task.expanded;
                renderAllTasks();
            };

            // 5) Добавляем задачу в контейнер
            container.appendChild(taskEl);
        });
    });
}

// Закрытие меню по клику вне его
if (!window._calendarOutsideClickListener) {
    document.addEventListener('click', e => {
        if (!e.target.closest('.task-menu') && !e.target.closest('.task-menu-popup')) {
            document.querySelectorAll('.task-menu-popup').forEach(p => p.style.display = 'none');
            document.querySelectorAll('.task-item.blurred').forEach(el => el.classList.remove('blurred'));
        }
    });
    window._calendarOutsideClickListener = true;
}

function toggleTaskStatus(date, index) {
    const task = tasksByDate[date][index];
    if (task.status === 'none') {
        task.status = 'done';
    } else if (task.status === 'done') {
        task.status = 'expired';
    } else {
        task.status = 'none';
    }
    renderAllTasks();
}

document.getElementById('saveButton').onclick = saveTask;

async function editTask(date, index) {
    const task = tasksByDate[date][index];

    // Открываем модалку и заполняем поля реальными snake_case
    openAddTaskModal();
    document.getElementById('taskTitle').value = task.title;
    document.getElementById('taskDescription').value = task.description || '';
    document.getElementById('taskStartDate').value = task.start_date;
    document.getElementById('taskEndDate').value = task.end_date;
    document.getElementById('taskStartTime').value = task.start_time.split(' – ')[0];
    document.getElementById('taskEndTime').value = task.end_time.split(' – ')[1] || '';

    // Подписываем кнопку «Сохранить» на обновление, не трогая tasksByDate заранее
    document.getElementById('saveButton').onclick = async () => {
        const updatedTask = {
            title: document.getElementById('taskTitle').value.trim(),
            description: document.getElementById('taskDescription').value.trim(),
            start_date: task.start_date.split('.').reverse().join('-'),
            end_date: task.end_date ? task.end_date.split('.').reverse().join('-') : null,
            start_time: task.start_time.split(' – ')[0],
            end_time: task.end_time.split(' – ')[1] || null,
            status: task.status
        };

        try {
            const response = await fetch(`/calendar/tasks/${task.id}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                credentials: 'include',
                body: JSON.stringify(updatedTask)
            });
            if (!response.ok) throw new Error('Failed to update task');
            closeAddTaskModal();
            loadTasks();
        } catch (error) {
            showNotification('Ошибка при обновлении задачи');
        }
    };
}

async function deleteTask(date, index) {
    const task = tasksByDate[date][index];
    tasksByDate[date].splice(index, 1);
    if (tasksByDate[date].length === 0) delete tasksByDate[date];
    renderAllTasks();

    try {
        const response = await fetch(`/calendar/tasks/${task.id}`, {
            method: 'DELETE',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include'
        });
        if (!response.ok) throw new Error('Failed to delete task');
        loadTasks();
    } catch (error) {
        showNotification('Ошибка при удалении задачи');
    }
}

// Формат даты: "YYYY-MM-DD" → "DD месяц YYYY"
function formatDate(dateStr) {
    const months = [
        "января","февраля","марта","апреля","мая","июня",
        "июля","августа","сентября","октября","ноября","декабря"
    ];
    const [year, month, day] = dateStr.split('-');
    return `${parseInt(day)} ${months[parseInt(month) - 1]} ${year}`;
}

