const weekDaysContainer = document.getElementById('week-days');
const monthYearTitle = document.getElementById('month-year');
const monthDaysContainer = document.getElementById('monthDays');
const daysContainer = document.getElementById('month-week-days');
const monthNames = [
    'Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь',
    'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь'
];

function renderTasksList(tasks, date) {
    const container = document.getElementById('tasksContainer');
    tasks.forEach((task, index) => {
        const taskEl = document.createElement('div');
        taskEl.className = 'task-item';
        taskEl.dataset.date = date;
        taskEl.dataset.index = index;
        if (task.expanded) taskEl.classList.add('expanded');

        let statusClass = '';
        if (task.status === 'done')    statusClass = ' done';
        else if (task.status === 'expired') statusClass = ' expired';

        taskEl.innerHTML = `
            <div class="task-status${statusClass}"></div>
            <div class="task-details">
                <div class="task-title-wrapper">
                    <div class="task-title">${task.title}</div>
                    <div class="task-time">
                        ${task.start_time}${task.end_time ? ' – ' + task.end_time : ''}
                    </div>
                </div>
                ${task.description ? `<div class="task-description">${task.description}</div>` : ''}
            </div>
            ${task.expanded ? `
            <div class="task-menu">
                <div class="task-menu-popup">
                    <button class="edit-btn">
                        <span class="popup-text edit-text">Редактировать</span>
                        <img src="/common/images/edit.svg" class="popup-icon" alt="Редактировать"/>
                    </button>
                    <button class="delete-btn">
                        <span class="popup-text delete-text">Удалить</span>
                        <img src="/common/images/delete.svg" class="popup-icon" alt="Удалить"/>
                    </button>
                </div>
            </div>
            ` : ''}
        `;
        container.appendChild(taskEl);
    });
}


function handleDateClick(selectedDate) {
    // Сброс подсветки предыдущей даты
    document.querySelectorAll('.week-days div, .month-day').forEach(el => {
        el.classList.remove('selected-date');
    });

    // Подсветка выбранной ячейки в месячном и недельном виде
    const selectedMonthDay = document.querySelector(`.month-day[data-date="${selectedDate}"]`);
    if (selectedMonthDay) selectedMonthDay.classList.add('selected-date');
    const selectedWeekDay = document.querySelector(`.week-days div[data-date="${selectedDate}"]`);
    if (selectedWeekDay) selectedWeekDay.classList.add('selected-date');

    // Отфильтровать и показать задачи на выбранную дату
    const container = document.getElementById('tasksContainer');
    const filtered = tasksByDate[selectedDate] || [];

    // Если нет задач - выводим сообщение и выходим
    if (!filtered.length) {
        container.innerHTML = '<p class="no-tasks">Нет задач на эту дату</p>';
    } else {
        container.innerHTML = '';
        renderTasksList(filtered, selectedDate);
    }
}

// ====== Обновление заголовка с месяцем и годом ======
function updateMonthYearTitle(date) {
    monthYearTitle.innerHTML = `
        <span class="month-text">${monthNames[date.getMonth()]}</span>
        <span class="year-text">${date.getFullYear()}</span>
    `;
}

// ====== Создание дней недели в месячном календаре ======
function renderDayNames(containerId) {
    const container = document.getElementById(containerId);
    const dayNames = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];

    container.innerHTML = '';
    dayNames.forEach(name => {
        const div = document.createElement('div');
        div.className = 'day-name';
        div.textContent = name;
        container.appendChild(div);
    });
}

// ====== Генерация недельного календаря ======
function generateWeekDays(date) {
    const today = new Date();
    const currentDay = date.getDay();
    const dayOffset = currentDay === 0 ? -6 : 1 - currentDay;
    const startOfWeek = new Date(date);
    startOfWeek.setDate(date.getDate() + dayOffset);

    const daysOfWeek = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];

    weekDaysContainer.innerHTML = '';

    for (let i = 0; i < 7; i++) {
        const dayDate = new Date(startOfWeek);
        dayDate.setDate(startOfWeek.getDate() + i);

        const day = dayDate.getDate();
        const dayName = daysOfWeek[i];
        const isToday = dayDate.toDateString() === today.toDateString();

        const dayDiv = document.createElement('div');
        if (isToday) dayDiv.classList.add('active');

        // Название дня
        const dayNameSpan = document.createElement('span');
        dayNameSpan.className = 'day-name';
        dayNameSpan.textContent = dayName;

        // Число
        const dayNumberSpan = document.createElement('span');
        dayNumberSpan.className = 'day-number';
        dayNumberSpan.textContent = day;

        // Добавляем их в блок
        dayDiv.appendChild(dayNameSpan);
        dayDiv.appendChild(dayNumberSpan);

        // Форматированная дата
        const formattedDate = `${String(dayDate.getDate()).padStart(2, '0')}.${String(dayDate.getMonth() + 1).padStart(2, '0')}.${dayDate.getFullYear()}`;
        dayDiv.dataset.date = formattedDate;
        dayDiv.addEventListener('click', () => handleDateClick(formattedDate));

        // Контейнер для точек
        const dotContainer = document.createElement('div');
        dotContainer.className = 'task-dots';

        const tasks = tasksByDate[formattedDate];
        if (tasks && tasks.length > 0) {
            const hasDone = tasks.some(t => t.status === 'done');
            const hasExpired = tasks.some(t => t.status === 'expired');
            const hasActive = tasks.some(t => !t.status || t.status === 'none');

            if (hasExpired) {
                const dot = document.createElement('div');
                dot.className = 'task-dot expired';
                dotContainer.appendChild(dot);
            }
            if (hasDone) {
                const dot = document.createElement('div');
                dot.className = 'task-dot done';
                dotContainer.appendChild(dot);
            }
            if (hasActive) {
                const dot = document.createElement('div');
                dot.className = 'task-dot active';
                dotContainer.appendChild(dot);
            }
        }
        dayDiv.appendChild(dotContainer);
        weekDaysContainer.appendChild(dayDiv);
    }
    updateMonthYearTitle(date);

    // Автоматический выбор сегодняшней даты или первой в неделе
    const todayStr = `${String(today.getDate()).padStart(2, '0')}.${String(today.getMonth() + 1).padStart(2, '0')}.${today.getFullYear()}`;
    let selectedDateEl = weekDaysContainer.querySelector(`[data-date="${todayStr}"]`);
    if (!selectedDateEl) {
        selectedDateEl = weekDaysContainer.querySelector('.week-days div');
    }
    if (selectedDateEl) {
        const selectedDate = selectedDateEl.dataset.date;
        selectedDateEl.classList.add('selected-date');
        handleDateClick(selectedDate);
    }
}

// ====== Генерация месячного календаря ======
function renderMonthDays(date) {
    const year = date.getFullYear();
    const month = date.getMonth();
    const firstDayOfMonth = new Date(year, month, 1);
    const lastDayOfMonth = new Date(year, month + 1, 0);
    const startDay = firstDayOfMonth.getDay() || 7;
    const daysInMonth = lastDayOfMonth.getDate();

    daysContainer.innerHTML = '';
    const dayNames = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];
    dayNames.forEach(name => {
        const div = document.createElement('div');
        div.className = 'day-name';
        div.textContent = name;
        daysContainer.appendChild(div);
    });

    monthDaysContainer.innerHTML = '';

    for (let i = 1; i < startDay; i++) {
        const emptyCell = document.createElement('div');
        emptyCell.className = 'month-day empty';
        monthDaysContainer.appendChild(emptyCell);
    }

    const today = new Date();
    for (let day = 1; day <= daysInMonth; day++) {
        const cell = document.createElement('div');
        cell.className = 'month-day';

        const formattedDate = `${day.toString().padStart(2, '0')}.${(month + 1).toString().padStart(2, '0')}.${year}`;
        cell.dataset.date = formattedDate;
        cell.addEventListener('click', () => handleDateClick(formattedDate));

        if (today.getFullYear() === year && today.getMonth() === month && today.getDate() === day) {
            cell.classList.add('today');
        }
        cell.textContent = day;

        const tasks = tasksByDate[formattedDate];
        if (tasks && tasks.length > 0) {
            const dotContainer = document.createElement('div');
            dotContainer.classList.add('task-dots');

            const hasDone = tasks.some(t => t.status === 'done');
            const hasExpired = tasks.some(t => t.status === 'expired');
            const hasActive = tasks.some(t => !t.status || t.status === 'none');

            if (hasExpired) {
                const dot = document.createElement('div');
                dot.className = 'task-dot expired';
                dotContainer.appendChild(dot);
            }
            if (hasDone) {
                const dot = document.createElement('div');
                dot.className = 'task-dot done';
                dotContainer.appendChild(dot);
            }
            if (hasActive) {
                const dot = document.createElement('div');
                dot.className = 'task-dot active';
                dotContainer.appendChild(dot);
            }
            cell.appendChild(dotContainer);
        }
        monthDaysContainer.appendChild(cell);
    }

    // Автоматический выбор сегодняшней даты или первой в месяце
    const todayStr = `${String(today.getDate()).padStart(2, '0')}.${String(today.getMonth() + 1).padStart(2, '0')}.${today.getFullYear()}`;
    let selectedDateEl = monthDaysContainer.querySelector(`[data-date="${todayStr}"]`);
    if (!selectedDateEl) {
        selectedDateEl = monthDaysContainer.querySelector('.month-day:not(.empty)');
    }
    if (selectedDateEl) {
        const selectedDate = selectedDateEl.dataset.date;
        selectedDateEl.classList.add('selected-date');
        handleDateClick(selectedDate);
    }
}

// function renderMonthDays(date) {
//     // Показать дни недели
//     const dayNames = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];
//     daysContainer.innerHTML = '';
//     dayNames.forEach(name => {
//         const div = document.createElement('div');
//         div.className = 'day-name';
//         div.textContent = name;
//         daysContainer.appendChild(div);
//     });

//     monthDaysContainer.innerHTML = '';

//     const year = date.getFullYear();
//     const month = date.getMonth();
//     const firstDayOfMonth = new Date(year, month, 1);
//     const lastDayOfMonth = new Date(year, month + 1, 0);
//     const startDay = firstDayOfMonth.getDay() || 7;
//     const daysInMonth = lastDayOfMonth.getDate();

//     // Заполнить пустыми ячейками до начала месяца
//     for (let i = 1; i < startDay; i++) {
//         const emptyCell = document.createElement('div');
//         emptyCell.className = 'month-day empty';
//         monthDaysContainer.appendChild(emptyCell);
//     }

//     const today = new Date();
//     for (let day = 1; day <= daysInMonth; day++) {
//         const cell = document.createElement('div');
//         cell.className = 'month-day';

//         const formattedDate = `${day.toString().padStart(2, '0')}.${(month + 1).toString().padStart(2, '0')}.${year}`;
//         cell.dataset.date = formattedDate;
//         cell.addEventListener('click', () => handleDateClick(formattedDate));

//         if ( today.getFullYear() === year && today.getMonth() === month && today.getDate() === day) {
//             cell.classList.add('today');
//         }
//         cell.textContent = day;

//         // ===== Добавляем точки =====
//         const tasks = tasksByDate[formattedDate];
//         if (tasks && tasks.length > 0) {
//             const dotContainer = document.createElement('div');
//             dotContainer.classList.add('task-dots');

//             const hasDone = tasks.some(t => t.status === 'done');
//             const hasExpired = tasks.some(t => t.status === 'expired');
//             const hasActive = tasks.some(t => !t.status || t.status === 'none');

//             if (hasExpired) {
//                 const dot = document.createElement('div');
//                 dot.className = 'task-dot expired';
//                 dotContainer.appendChild(dot);
//             }

//             if (hasDone) {
//                 const dot = document.createElement('div');
//                 dot.className = 'task-dot done';
//                 dotContainer.appendChild(dot);
//             }

//             if (hasActive) {
//                 const dot = document.createElement('div');
//                 dot.className = 'task-dot active';
//                 dotContainer.appendChild(dot);
//             }

//             cell.appendChild(dotContainer);
//         }
//         monthDaysContainer.appendChild(cell);
//     }
// }