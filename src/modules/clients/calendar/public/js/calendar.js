async function loadTasks() {
    try {
        const response = await fetch('/calendar/tasks');
        if (!response.ok) throw new Error('Failed to load tasks');
        const tasks = await response.json();
        tasksByDate = {};
        tasks.forEach(task => {
            const key = task.start_date.split('-').reverse().join('.'); // "YYYY-MM-DD" -> "DD.MM.YYYY"
            if (!tasksByDate[key]) tasksByDate[key] = [];
            tasksByDate[key].push({
                id: task.id,
                title: task.title,
                description: task.description,
                startDate: task.start_date.split('-').reverse().join('.'),
                endDate: task.end_date ? task.end_date.split('-').reverse().join('.') : '',
                time: `${task.start_time} – ${task.end_time || ''}`,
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

window.onload = () => {
    loadTasks();

    const savedTasks = JSON.parse(localStorage.getItem('tasksByDate'));
    if (savedTasks) Object.assign(tasksByDate, savedTasks);
    const weekDaysContainer = document.getElementById('week-days');
    const monthDaysContainer = document.getElementById('monthDays');
    const monthYearTitle = document.getElementById('month-year');

    let currentDate = new Date();
    let selectedMonth = currentDate.getMonth();
    let selectedYear = currentDate.getFullYear();
    let isWeekView = true;

    const monthNames = [
        'Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь',
        'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь'
    ];

    // ====== Переключение между неделей и месяцем ======
    function toggleCalendarView() {
        const weekCalendar = document.getElementById('weekCalendar');
        const monthCalendar = document.getElementById('monthCalendar');
        const isWeekVisible = window.getComputedStyle(weekCalendar).display !== 'none';

        if (isWeekVisible) {
            weekCalendar.style.display = 'none';
            monthCalendar.style.display = 'block';
            document.getElementById('monthGridContainer').style.display = 'flex';
            renderMonthDays(currentDate); 
            isWeekView = false;
        } else {
            monthCalendar.style.display = 'none';
            weekCalendar.style.display = 'block';
            generateWeekDays(currentDate);
            isWeekView = true;
        }
    }
    window.toggleCalendarView = toggleCalendarView;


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

            // Контейнер для точек (всегда добавляется)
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
            // Всегда добавляем контейнер с точками
            dayDiv.appendChild(dotContainer);
            weekDaysContainer.appendChild(dayDiv);
        }
        updateMonthYearTitle(date);
    }


    // ====== Генерация месячного календаря ======
    function renderMonthDays(date) {
        const container = document.getElementById('monthDays');
        const daysContainer = document.getElementById('month-week-days');

        // Показать дни недели
        const dayNames = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];
        daysContainer.innerHTML = '';
        dayNames.forEach(name => {
            const div = document.createElement('div');
            div.className = 'day-name';
            div.textContent = name;
            daysContainer.appendChild(div);
        });

        container.innerHTML = '';

        const year = date.getFullYear();
        const month = date.getMonth();

        const firstDayOfMonth = new Date(year, month, 1);
        const lastDayOfMonth = new Date(year, month + 1, 0);
        const startDay = firstDayOfMonth.getDay() || 7;
        const daysInMonth = lastDayOfMonth.getDate();

        // Заполнить пустыми ячейками до начала месяца
        for (let i = 1; i < startDay; i++) {
            const emptyCell = document.createElement('div');
            emptyCell.className = 'month-day empty';
            container.appendChild(emptyCell);
        }

        const today = new Date();
        for (let day = 1; day <= daysInMonth; day++) {
            const cell = document.createElement('div');
            cell.className = 'month-day';

            const formattedDate = `${day.toString().padStart(2, '0')}.${(month + 1).toString().padStart(2, '0')}.${year}`;
            cell.dataset.date = formattedDate;
            cell.addEventListener('click', () => handleDateClick(formattedDate));

            if (
                today.getFullYear() === year &&
                today.getMonth() === month &&
                today.getDate() === day
            ) {
                cell.classList.add('today');
            }
            cell.textContent = day;

            // ===== Добавляем точки =====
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
            container.appendChild(cell);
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

    // ====== Перелистывание недели ======
    function changeWeek(offset) {
        currentDate.setDate(currentDate.getDate() + offset * 7);
        generateWeekDays(currentDate);
    }
    window.changeWeek = changeWeek;

    // ====== Выбор месяца/года через модалку ======
    const modal = document.getElementById('monthYearModal');
    const monthList = document.getElementById('monthList');
    const yearList = document.getElementById('yearList');
    const confirmBtn = document.getElementById('confirm-date');
    const thisYear = new Date().getFullYear();

    function openMonthYearSelector() {
        modal.style.display = 'flex';
        document.body.style.overflow = 'hidden';

        fillPicker(monthList, monthNames, selectedMonth, 'month-item');

        const years = [];
        for (let y = 2000; y <= thisYear + 5; y++) years.push(y);

        fillPicker(yearList, years, years.indexOf(selectedYear), 'year-item');

        setTimeout(() => {
            scrollToSelected(monthList);
            scrollToSelected(yearList);
        }, 0);
    }

    function closeMonthYearSelector(e) {
        if (e.target === modal) {
            modal.style.display = 'none';
            document.body.style.overflow = '';
        }
    }

    function closeMonthYearSelector(e) {
        const modal = document.getElementById('monthYearModal');
        if (!e || e.target === modal) {
            modal.style.display = 'none';
            document.body.style.overflow = '';
        }
    }

    function emptyItem(className) {
        const div = document.createElement('div');
        div.classList.add(className);
        div.style.visibility = 'hidden';
        div.textContent = '—';
        return div;
    }

    function fillPicker(list, items, selectedIndex, className) {
        list.innerHTML = '';
        list.appendChild(emptyItem(className));
        list.appendChild(emptyItem(className));

        items.forEach((item, i) => {
            const div = document.createElement('div');
            div.classList.add(className);
            div.textContent = item;
            if (i === selectedIndex) div.classList.add('selected');
            list.appendChild(div);
        });

        list.appendChild(emptyItem(className));
        list.appendChild(emptyItem(className));
    }

    function scrollToSelected(list) {
        const selected = list.querySelector('.selected');
        if (selected) {
            selected.scrollIntoView({ block: 'center', behavior: 'auto' });
        }
    }

    function centerClosestItem(list, isMonth = true) {
        const items = Array.from(list.children).filter(item => item.style.visibility !== 'hidden');
        const listRect = list.getBoundingClientRect();
        const centerY = listRect.top + list.clientHeight / 2;

        let closestItem = null;
        let closestDistance = Infinity;

        items.forEach(item => {
            const itemRect = item.getBoundingClientRect();
            const itemCenter = itemRect.top + itemRect.height / 2;
            const distance = Math.abs(centerY - itemCenter);

            if (distance < closestDistance) {
                closestDistance = distance;
                closestItem = item;
            }
        });

        if (closestItem) {
            closestItem.scrollIntoView({ behavior: 'smooth', block: 'center' });
            list.querySelectorAll('div').forEach(div => div.classList.remove('selected'));
            closestItem.classList.add('selected');

            if (isMonth) {
                selectedMonth = monthNames.indexOf(closestItem.textContent);
            } else {
                selectedYear = parseInt(closestItem.textContent);
            }
        }
    }

    monthList.addEventListener('scroll', () => {
        clearTimeout(monthList._scrollTimeout);
        monthList._scrollTimeout = setTimeout(() => centerClosestItem(monthList, true), 100);
    });

    yearList.addEventListener('scroll', () => {
        clearTimeout(yearList._scrollTimeout);
        yearList._scrollTimeout = setTimeout(() => centerClosestItem(yearList, false), 100);
    });

    confirmBtn.addEventListener('click', () => {
        currentDate.setFullYear(selectedYear);
        currentDate.setMonth(selectedMonth);
        modal.style.display = 'none';
        document.body.style.overflow = '';

        if (isWeekView) {
            generateWeekDays(currentDate);
        } else {
            renderMonthDays(currentDate);
        }
    });

    monthYearTitle.addEventListener('click', openMonthYearSelector);
    window.openMonthYearSelector = openMonthYearSelector;
    window.closeMonthYearSelector = closeMonthYearSelector;

    // ====== Инициализация ======
    renderDayNames('month-week-days');
    generateWeekDays(currentDate);

    window.generateWeekDays = generateWeekDays;
    window.renderMonthDays = renderMonthDays;
};


function handleDateClick(selectedDate) {
    // Сброс прошлой активности
    document.querySelectorAll('.week-days div').forEach(el => {
        el.classList.remove('selected-date');
    });

    document.querySelectorAll('.month-day').forEach(el => {
        el.classList.remove('selected-date');
    });
    const selectedMonthDay = document.querySelector(`.month-day[data-date="${selectedDate}"]`);
    if (selectedMonthDay) selectedMonthDay.classList.add('selected-date');


    // Подсветить текущий активный день
    const selected = document.querySelector(`.week-days div[data-date="${selectedDate}"]`);
    if (selected) selected.classList.add('selected-date');

    // Отфильтровать и показать задачи на выбранную дату
    const allTasks = JSON.parse(localStorage.getItem('tasks')) || [];
    const filtered = allTasks.filter(task => task.date === selectedDate);

    const container = document.getElementById('tasksContainer');
    container.innerHTML = '';

    if (filtered.length === 0) {
        container.innerHTML = '<p class="no-tasks">Нет задач на эту дату</p>';
        return;
    }

    filtered.forEach(task => {
        const taskEl = document.createElement('div');
        taskEl.className = 'task-item';
        taskEl.innerHTML = `
            <div class="task-title-wrapper">
                <span class="task-title">${task.title}</span>
                <span class="task-time">${task.time}</span>
            </div>
            <div class="task-description">${task.description}</div>
        `;
        container.appendChild(taskEl);
    });
}
