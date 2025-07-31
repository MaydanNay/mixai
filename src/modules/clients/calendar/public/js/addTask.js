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
    document.getElementById('saveButton').onclick = saveTask;
}

function renderAllTasks() {
    const container = document.getElementById('tasksContainer');
    container.innerHTML = '';

    // Перебираем даты в порядке возрастания
    const dates = Object.keys(tasksByDate).sort();
    dates.forEach(date => renderTasksList(tasksByDate[date], date));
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


function toggleTaskStatus(date, index) {
    const task = tasksByDate[date][index];
    if (task.status === 'none') {
        task.status = 'done';
    } else if (task.status === 'done') {
        task.status = 'expired';
    } else {
        task.status = 'none';
    }
    handleDateClick(date);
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