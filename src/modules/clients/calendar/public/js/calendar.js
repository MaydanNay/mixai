// src/modules/clients/calendar/public/js/calendar.js

window.onload = async () => {
    await loadTasks();

    window.isWeekView = true;
    window.currentCalendarDate = new Date();
    let selectedMonth = window.currentCalendarDate.getMonth();
    let selectedYear = window.currentCalendarDate.getFullYear();


    // ====== Переключение между неделей и месяцем ======
    function toggleCalendarView() {
        const weekCalendar = document.getElementById('weekCalendar');
        const monthCalendar = document.getElementById('monthCalendar');
        const isWeekVisible = window.getComputedStyle(weekCalendar).display !== 'none';

        if (isWeekVisible) {
            weekCalendar.style.display = 'none';
            monthCalendar.style.display = 'block';
            document.getElementById('monthGridContainer').style.display = 'flex';
            renderMonthDays(new Date(window.currentCalendarDate));
            window.isWeekView = false;
        } else {
            monthCalendar.style.display = 'none';
            weekCalendar.style.display = 'block';
            generateWeekDays(new Date(window.currentCalendarDate));
            window.isWeekView = true;
        }
    }
    window.toggleCalendarView = toggleCalendarView;

    // ====== Перелистывание недели ======
    function changeWeek(offset) {
        const d = new Date(window.currentCalendarDate);
        d.setDate(d.getDate() + offset * 7);
        window.currentCalendarDate = d;
        generateWeekDays(new Date(window.currentCalendarDate));
    }
    window.changeWeek = changeWeek;

    // ====== Выбор месяца / года через модалку ======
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
        div.textContent = '-';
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
        if (selected) selected.scrollIntoView({ block: 'center', behavior: 'auto' });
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
        const d = new Date(window.currentCalendarDate);
        d.setFullYear(selectedYear);
        d.setMonth(selectedMonth);

        window.currentCalendarDate = d;
        modal.style.display = 'none';
        document.body.style.overflow = '';

        if (window.isWeekView) {
            generateWeekDays(new Date(window.currentCalendarDate));
        } else {
            renderMonthDays(new Date(window.currentCalendarDate));
        }
    });

    monthYearTitle.addEventListener('click', openMonthYearSelector);
    window.openMonthYearSelector = openMonthYearSelector;
    window.closeMonthYearSelector = closeMonthYearSelector;

    // Инициализация календаря
    renderDayNames('month-week-days');
    if (window.isWeekView) {
        generateWeekDays(new Date(window.currentCalendarDate));
    } else {
        renderMonthDays(new Date(window.currentCalendarDate));
    }

    window.generateWeekDays = generateWeekDays;
    window.renderMonthDays = renderMonthDays;

    // Делегированный обработчик для кликов по задачам
    const tasksContainer = document.getElementById('tasksContainer');
    tasksContainer.addEventListener('click', e => {
        const taskEl = e.target.closest('.task-item');
        if (!taskEl) return;

        const { date, index } = taskEl.dataset;

        // Статус
        if (e.target.closest('.task-status')) {
            e.stopPropagation();
            toggleTaskStatus(date, index);
            return;
        }

        // Редактировать
        if (e.target.closest('.edit-btn')) {
            e.stopPropagation();
            editTask(date, index);
            document.querySelectorAll('.task-item.blurred').forEach(el => el.classList.remove('blurred'));
            document.querySelectorAll('.task-menu-popup.visible').forEach(p => p.classList.remove('visible'));
            return;
        }

        // Удалить
        if (e.target.closest('.delete-btn')) {
            e.stopPropagation();
            deleteTask(date, index);
            document.querySelectorAll('.task-item.blurred').forEach(el => el.classList.remove('blurred'));
            document.querySelectorAll('.task-menu-popup.visible').forEach(p => p.classList.remove('visible'));
            return;
        }

        // Открытие меню "Три точки"
        if (e.target.closest('.task-menu')) {
            e.stopPropagation();
            const popupEl = taskEl.querySelector('.task-menu-popup');
            if (!popupEl) return;

            // Закрываем все открытые попапы и убираем блюр
            // document.querySelectorAll('.task-menu-popup.visible').forEach(other => {
            //     if (other !== popupEl) {
            //         other.classList.remove('visible');
            //         const otherItem = other.closest('.task-item');
            //         const otherContent = otherItem.querySelector('.task-content');
            //         if (otherContent) otherContent.classList.remove('blurred-content');
            //     }
            // });
            document.querySelectorAll('.task-item.blurred').forEach(el => el.classList.remove('blurred'));
            document.querySelectorAll('.task-menu-popup.visible').forEach(p => p.classList.remove('visible'));

            // Позиционируем текущий
            popupEl.style.position = 'absolute';
            popupEl.style.top = `100%`;
            const isVisible = popupEl.classList.toggle('visible');
            taskEl.classList.toggle('blurred', isVisible);

            return;
        }
        tasksByDate[date][index].expanded = !tasksByDate[date][index].expanded;
        const selectedDate = document.querySelector('.selected-date').dataset.date;
        handleDateClick(selectedDate);
    });
};