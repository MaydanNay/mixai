// src/modules/clients/calendar/public/js/addTask.js

// helper: форматирует Date или строку в "DD.MM.YYYY"
function formatLocalDate(dateInput) {
    const d = (dateInput instanceof Date) ? dateInput : new Date(dateInput);
    return `${String(d.getDate()).padStart(2, '0')}.${String(d.getMonth() + 1).padStart(2, '0')}.${d.getFullYear()}`;
}

// helper: форматирует Date или строку в "DD.MM.YYYY"
function formatLocalDate(dateInput) {
    const d = (dateInput instanceof Date) ? dateInput : new Date(dateInput);
    return `${String(d.getDate()).padStart(2, '0')}.${String(d.getMonth() + 1).padStart(2, '0')}.${d.getFullYear()}`;
}

function openAddTaskModal() {
    const modal = document.getElementById('addTaskModal');
    modal.style.display = 'block';

    // если пользователь был на конкретной дате — используем её
    const selectedEl = document.querySelector('.selected-date');
    let defaultDate = null;

    if (selectedEl && selectedEl.dataset && selectedEl.dataset.date) {
        defaultDate = selectedEl.dataset.date;
    } else if (window.currentCalendarDate) {
        defaultDate = formatLocalDate(window.currentCalendarDate);
    } else {
        defaultDate = formatLocalDate(new Date());
    }

    // заполняем поля дат по умолчанию (Start будет установлен, End оставим пустым)
    document.getElementById('taskStartDate').value = defaultDate;
    document.getElementById('taskEndDate').value = '';

    // сброс остальных полей, но оставляем время пустым
    document.getElementById('taskTitle').value = '';
    document.getElementById('taskDescription').value = '';
    document.getElementById('taskStartTime').value = '';
    document.getElementById('taskEndTime').value = '';

    // по умолчанию кнопка сохраняет новую задачу (editTask переопределяет onclick)
    document.getElementById('saveButton').onclick = saveTask;
}

function closeAddTaskModal() {
    document.getElementById('addTaskModal').style.display = 'none';
    document.getElementById('taskTitle').value = '';
    document.getElementById('taskDescription').value = '';
    document.getElementById('taskStartDate').value = '';
    document.getElementById('taskEndDate').value = '';
    document.getElementById('taskStartTime').value = '';
    document.getElementById('taskEndTime').value = '';
    document.getElementById('saveButton').onclick = saveTask;
}


// Закрытие меню по клику вне его
if (!window._calendarOutsideClickListener) {
    document.addEventListener('click', e => {
        if (!e.target.closest('.task-menu') && !e.target.closest('.task-menu-popup')) {
            document.querySelectorAll('.task-menu-popup.visible').forEach(p => p.classList.remove('visible'));
            document.querySelectorAll('.task-item.blurred').forEach(el => el.classList.remove('blurred'));
        }
    });
    window._calendarOutsideClickListener = true;
}


async function toggleTaskStatus(date, index) {
    const task = tasksByDate[date][index];

    // Локально переключаем статус
    if (task.status === 'none') {
        task.status = 'done';
    } else if (task.status === 'done') {
        task.status = 'expired';
    } else {
        task.status = 'none';
    }

    // Формируем payload
    const updatedTask = {
        title: task.title,
        description: task.description,
        start_date: task.start_date,
        end_date: task.end_date,
        start_time: task.start_time,
        end_time: task.end_time,
        status: task.status
    };

    LoadingOverlay.show();

    try {
        const resp = await fetch(`/calendar/tasks/${task.task_id}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include',
            body: JSON.stringify(updatedTask)
        });
        if (!resp.ok) throw new Error('Failed to update status');

        handleDateClick(date);

        const displayDate = new Date(window.currentCalendarDate || new Date());
        if (window.isWeekView) {
            generateWeekDays(displayDate);
        } else {
            renderMonthDays(displayDate);
        }
    } catch (err) {
        console.error('Не удалось сохранить статус на сервере:', err);
        showNotification('Ошибка при смене статуса задачи');
    } finally {    
        LoadingOverlay.hide();
    }
}

document.getElementById('saveButton').onclick = saveTask;












// Формат даты: "YYYY-MM-DD" → "DD месяц YYYY"
function formatDate(dateStr) {
    const months = [
        "января", "февраля", "марта", "апреля", "мая", "июня",
        "июля", "августа", "сентября", "октября", "ноября", "декабря"
    ];
    const [year, month, day] = dateStr.split('-');
    return `${parseInt(day)} ${months[parseInt(month) - 1]} ${year}`;
}