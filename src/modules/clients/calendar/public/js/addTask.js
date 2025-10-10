// src/modules/clients/calendar/public/js/addTask.js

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

    // заполняем поля дат по умолчанию
    document.getElementById('taskStartDate').value = defaultDate;
    document.getElementById('taskEndDate').value = defaultDate;

    const displayStart = document.getElementById('displayStartDate');
    const displayEnd = document.getElementById('displayEndDate');
    if (displayStart) displayStart.textContent = defaultDate;
    if (displayEnd) displayEnd.textContent = defaultDate;

    // сброс остальных полей, но оставляем время пустым
    document.getElementById('taskTitle').value = '';
    document.getElementById('taskDescription').value = '';

    // --- ставим текущее время (округл. до 5 минут) в поля времени по умолчанию ---
    (function setDefaultTimesNow() {
        const now = new Date();
        const hh = String(now.getHours()).padStart(2,'0');
        let mm = Math.round(now.getMinutes() / 5) * 5;
        if (mm === 60) mm = 55;
        const mms = String(mm).padStart(2,'0');

        const startInput = document.getElementById('taskStartTime');
        const endInput = document.getElementById('taskEndTime');
        if (startInput) startInput.value = `${hh}:${mms}`;
        if (endInput)   endInput.value   = `${hh}:${mms}`;

        // также синхронизируем дисплеи в модалке времени (если она открыта позже)
        const dispS = document.getElementById('displayStartTime');
        const dispE = document.getElementById('displayEndTime');
        if (dispS) dispS.textContent = `${hh}:${mms}`;
        if (dispE) dispE.textContent = `${hh}:${mms}`;
    })();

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