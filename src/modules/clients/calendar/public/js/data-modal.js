// src/modules/clients/calendar/public/js/data-modal.js

document.addEventListener('DOMContentLoaded', () => {
    let selDayStart = '01'
    let selMonStart = '01' 
    let selYearStart = String(new Date().getFullYear());

    let selDayEnd = '01'
    let selMonEnd = '01' 
    let selYearEnd = String(new Date().getFullYear());

    let dateListsInitialized = false;

    // Открыть модалку дат
    window.openDateModal = function(block = 'Start') {
        const dateModal = document.getElementById('dateModal');
        dateModal.style.display = 'flex';
        document.body.style.overflow = 'hidden';

        fillDateLists();

        // Попробуем прочитать текущее значение из соответствующего поля (формат DD.MM.YYYY)
        const srcInput = block === 'Start' ? document.getElementById('taskStartDate')
            : document.getElementById('taskEndDate');
        let d, m, y;

        if (srcInput && srcInput.value && /^\d{2}\.\d{2}\.\d{4}$/.test(srcInput.value)) {
            [d, m, y] = srcInput.value.split('.');
        } else if (block === 'End') {
            const startInput = document.getElementById('taskStartDate');
            if (startInput && startInput.value && /^\d{2}\.\d{2}\.\d{4}$/.test(startInput.value)) {
                [d, m, y] = startInput.value.split('.');
            } else {
                const today = new Date();
                d = String(today.getDate()).padStart(2, '0');
                m = String(today.getMonth() + 1).padStart(2, '0');
                y = String(today.getFullYear());
            }
        } else {
            const today = new Date();
            d = String(today.getDate()).padStart(2, '0');
            m = String(today.getMonth() + 1).padStart(2, '0');
            y = String(today.getFullYear());
        }

        // Выбираем нужные списки и скроллим карусели к выбранной дате
        const dayListId = block === 'Start' ? 'startDayList' : 'endDayList';
        const monthListId = block === 'Start' ? 'startMonthList' : 'endMonthList';
        const yearListId = block === 'Start' ? 'startYearList' : 'endYearList';

        const dayList = document.getElementById(dayListId);
        const monthList = document.getElementById(monthListId);
        const yearList = document.getElementById(yearListId);

        // маленькая проверка наличия элементов
        if (dayList && monthList && yearList) {
            const bufLenDay = Math.floor(dayList.children.length / 3);
            const bufLenMonth = Math.floor(monthList.children.length / 3);
            const bufLenYear = Math.floor(yearList.children.length / 3);

            const dayIndex = Number(d) - 1;
            const monthIndex = Number(m) - 1;

            // Найти индекс года в видимом массиве (берём базовую середину из трёх буферов)
            let yearIndex = 0;
            for (let i = 0; i < yearList.children.length; i++) {
                if (yearList.children[i].textContent === y) {
                    yearIndex = i % bufLenYear;
                    break;
                }
            }

            // вычисляем реальные индексы для scrollToCenter (bufLen + индекс)
            const targetDayIndex   = bufLenDay + dayIndex;
            const targetMonthIndex = bufLenMonth + monthIndex;
            const targetYearIndex  = bufLenYear + yearIndex;

            // прокрутка и установка выбранного элемента — только для текущего блока (Start или End)
            scrollToCenter(dayList, targetDayIndex);
            scrollToCenter(monthList, targetMonthIndex);
            scrollToCenter(yearList, targetYearIndex);

            // Установим переменные и обновим только нужный display (чтобы не трогать другой)
            if (block === 'Start') {
                selDayStart = String(d).padStart(2, '0');
                selMonStart = String(m).padStart(2, '0');
                selYearStart = String(y);
                updateDateDisplay('Start');
            } else {
                selDayEnd = String(d).padStart(2, '0');
                selMonEnd = String(m).padStart(2, '0');
                selYearEnd = String(y);
                updateDateDisplay('End');
            }

            // Гарантируем, что displayStartDate всегда соответствует реальному полю taskStartDate
            const startInput = document.getElementById('taskStartDate');
            if (startInput && startInput.value && /^\d{2}\.\d{2}\.\d{4}$/.test(startInput.value)) {
                const [sd, sm, sy] = startInput.value.split('.');
                selDayStart = String(sd).padStart(2, '0');
                selMonStart = String(sm).padStart(2, '0');
                selYearStart = String(sy);
                document.getElementById('displayStartDate').textContent = `${selDayStart}.${selMonStart}.${selYearStart}`;
            }

        }
        switchBlock(block);
    };

    // Закрыть модалку
    window.closeDateModal = function() {
        const dateModal = document.getElementById('dateModal');
        dateModal.style.display = 'none';
        document.body.style.overflow = '';
    };

    // Подтвердить выбор
    window.confirmDate = function() {
        document.getElementById('taskStartDate').value = document.getElementById('displayStartDate').textContent;
        document.getElementById('taskEndDate').value   = document.getElementById('displayEndDate').textContent;
        closeDateModal();
    };

    // Заполнить списки дней/месяцев/лет
    function fillDateLists() {
        if (dateListsInitialized) return;
        dateListsInitialized = true;

        const days = Array.from({ length: 31 }, (_, i) => String(i + 1).padStart(2, '0'));
        const months = Array.from({ length: 12 }, (_, i) => String(i + 1).padStart(2, '0'));
        const yearNow = new Date().getFullYear();
        const years = Array.from({ length: 11 }, (_, i) => String(yearNow - 5 + i));

        const today = new Date();
        const curDay = String(today.getDate()).padStart(2, '0');
        const curMonth = String(today.getMonth() + 1).padStart(2, '0');
        const curYear = String(today.getFullYear());

        const dayIndex = days.indexOf(curDay);
        const monthIndex = months.indexOf(curMonth);
        const yearIndex = years.indexOf(curYear);

        setupCarousel('startDayList', [...days, ...days, ...days], 'Start', 'day', dayIndex);
        setupCarousel('startMonthList', [...months, ...months, ...months], 'Start', 'mon', monthIndex);
        setupCarousel('startYearList', [...years, ...years, ...years], 'Start', 'year', yearIndex);

        setupCarousel('endDayList', [...days, ...days, ...days], 'End', 'day', dayIndex);
        setupCarousel('endMonthList', [...months, ...months, ...months], 'End', 'mon', monthIndex);
        setupCarousel('endYearList', [...years, ...years, ...years], 'End', 'year', yearIndex);
    }


    // Переключаем между Start/End
    window.switchBlock = function(block) {
        const dateModal = document.getElementById('dateModal');
        const listsWrapper = dateModal.querySelector('.lists-wrapper');

        // Подсветка поля
        dateModal.querySelectorAll('.date-block').forEach(el => {
            el.classList.toggle('active-block', el.dataset.block === block);
        });
        // Показываем нужные карусели
        listsWrapper.classList.toggle('start-active', block === 'Start');
        listsWrapper.classList.toggle('end-active', block === 'End');
    };

    // Создание одной карусели
    function setupCarousel(listId, buffer, block, type, initialIndex = 0) {
        const list = document.getElementById(listId);
        list.innerHTML = '';
        buffer.forEach(v => {
            const div = document.createElement('div');
            div.textContent = v;
            list.appendChild(div);
        });

        const bufLen = buffer.length / 3;
        const startIndex = bufLen + initialIndex;

        scrollToCenter(list, startIndex);
        selectValue(block, type, buffer[startIndex]);
        updateDateDisplay(block);

        list.addEventListener('scroll', () => {
            clearTimeout(list._scrollTimer);
            list._scrollTimer = setTimeout(() => {
                const val = centerAndMagnet(list);
                selectValue(block, type, val);
                updateDateDisplay(block);

                const idx = Array.from(list.children).findIndex(ch => ch.classList.contains('selected'));
                if (idx < bufLen / 2 || idx > bufLen * 2 + bufLen / 2) {
                    const offset = idx % bufLen;
                    scrollToCenter(list, bufLen + offset);
                }
            }, 100);
        });
    }


    // Центрирует ближайший к центру элемент
    function centerAndMagnet(list) {
        const items = Array.from(list.children);
        const midY  = list.getBoundingClientRect().top + list.clientHeight/2;
        let closest = null, dist = Infinity;

        items.forEach(item => {
            item.classList.remove('selected');
            const r = item.getBoundingClientRect();
            const d = Math.abs((r.top + r.height/2) - midY);
            if (d < dist) { dist = d; closest = item; }
        });
        if (closest) {
            closest.classList.add('selected');
            closest.scrollIntoView({ block: 'center', behavior: 'auto' });
            return closest.textContent;
        }
        return '';
    }

    // Скроллит до элемента и добавляет .selected
    function scrollToCenter(list, index) {
        const item = list.children[index];
        if (!item) return;
        // list.scrollTop = 0;

        item.scrollIntoView({ block: 'center', behavior: 'auto' });
        list.querySelectorAll('div').forEach(d => d.classList.remove('selected'));
        item.classList.add('selected');
    }

    // Сохраняет значение в переменных
    function selectValue(block, type, val) {
        if (block === 'Start') {
            if (type==='day')  selDayStart = val;
            if (type==='mon')  selMonStart = val;
            if (type==='year') selYearStart= val;
        } else {
            if (type==='day')  selDayEnd   = val;
            if (type==='mon')  selMonEnd   = val;
            if (type==='year') selYearEnd  = val;
        }
    }

    // Обновляет отображение дат
    function updateDateDisplay(block) {
        const d = block==='Start' ? selDayStart : selDayEnd;
        const m = block==='Start' ? selMonStart : selMonEnd;
        const y = block==='Start' ? selYearStart: selYearEnd;
        document.getElementById(block==='Start' ? 'displayStartDate' : 'displayEndDate').textContent = `${d}.${m}.${y}`;
    }
});
