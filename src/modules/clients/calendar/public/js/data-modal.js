document.addEventListener('DOMContentLoaded', () => {
    // === Переменные хранения значений ===
    let selDayStart = '01', selMonStart = '01', selYearStart = String(new Date().getFullYear());
    let selDayEnd = '01', selMonEnd = '01', selYearEnd = String(new Date().getFullYear());

    // Открыть модалку дат
    window.openDateModal = function(block = 'Start') {
        const dateModal = document.getElementById('dateModal');
        dateModal.style.display = 'flex';
        document.body.style.overflow = 'hidden';
        fillDateLists();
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
        list.scrollTop = 0;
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
