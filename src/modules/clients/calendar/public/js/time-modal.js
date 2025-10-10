// src/modules/clients/calendar/public/js/time-modal.js

const timeModal = document.getElementById('timeModal');
let selHourStart = '00', selMinStart = '00';
let selHourEnd = '00', selMinEnd = '00';

// Открыть модалку времени
function openTimeModal() {
    timeModal.style.display = 'flex';
    document.body.style.overflow = 'hidden';
    fillTimeLists();

    // helpers — массив минут должен совпадать с fillTimeLists()
    const mins = ['00','05','10','15','20','25','30','35','40','45','50','55'];

    // парсер hh:mm -> [hh, mm] с паддингом; если некорректно — возвращает null
    function parseHM(v) {
        if (!v || typeof v !== 'string') return null;
        const m = v.trim().match(/^(\d{1,2}):(\d{2})$/);
        if (!m) return null;
        const hh = String(Number(m[1])).padStart(2,'0');
        let mm = Number(m[2]);
        // округлим минуту к шагу 5 (как и в fillTimeLists)
        mm = Math.round(mm / 5) * 5;
        if (mm === 60) mm = 55;
        return [hh, String(mm).padStart(2,'0')];
    }

    // получаем текущие или из инпутов значения
    const startInputVal = document.getElementById('taskStartTime')?.value;
    const endInputVal   = document.getElementById('taskEndTime')?.value;

    const now = new Date();
    const nowH = String(now.getHours()).padStart(2,'0');
    let nowM = Math.round(now.getMinutes() / 5) * 5;
    if (nowM === 60) nowM = 55;
    const nowMs = String(nowM).padStart(2,'0');

    const [sh, sm] = parseHM(startInputVal) || [nowH, nowMs];
    const [eh, em] = parseHM(endInputVal)   || [nowH, nowMs];

    // прокрутка каруселей к нужным позициям и установка sel* / дисплеев
    requestAnimationFrame(() => {
        const startHourList = document.getElementById('startHourList');
        const startMinuteList = document.getElementById('startMinuteList');
        const endHourList = document.getElementById('endHourList');
        const endMinuteList = document.getElementById('endMinuteList');

        if (startHourList && startMinuteList) {
            const baseLenH = startHourList.children.length / 3;
            const hourIndex = Number(sh);
            scrollToCenter(startHourList, baseLenH + hourIndex);
            selHour('Start', String(sh).padStart(2,'0'));

            const baseLenM = startMinuteList.children.length / 3;
            const minIndex = Math.max(0, mins.indexOf(sm));
            scrollToCenter(startMinuteList, baseLenM + minIndex);
            selMin('Start', mins[minIndex]);

            updateDisplay('Start');
        }

        if (endHourList && endMinuteList) {
            const baseLenH = endHourList.children.length / 3;
            const hourIndexE = Number(eh);
            scrollToCenter(endHourList, baseLenH + hourIndexE);
            selHour('End', String(eh).padStart(2,'0'));

            const baseLenM = endMinuteList.children.length / 3;
            const minIndexE = Math.max(0, mins.indexOf(em));
            scrollToCenter(endMinuteList, baseLenM + minIndexE);
            selMin('End', mins[minIndexE]);

            updateDisplay('End');
        }
    });
}


// Закрыть модалку
function closeTimeModal() {
    timeModal.style.display = 'none';
    document.body.style.overflow = '';
}

// Заполнить списки часами и минутами и настроить прокрутку
function fillTimeLists() {
    const hours = Array.from({ length: 24 }, (_, i) => String(i).padStart(2, '0'));
    const mins = ['00', '05', '10', '15', '20', '25', '30', '35', '40', '45', '50', '55'];

    const now = new Date();
    const currentHour = String(now.getHours()).padStart(2, '0');
    const currentMinute = (() => {
        const m = now.getMinutes();
        const nearest = Math.round(m / 5) * 5;
        return String(nearest === 60 ? 55 : nearest).padStart(2, '0');
    })();

    const hourIndex = hours.indexOf(currentHour);
    const minIndex = mins.indexOf(currentMinute);

    setupCarousel('startHourList', [...hours, ...hours, ...hours], 'Start', true, hourIndex);
    setupCarousel('startMinuteList', [...mins, ...mins, ...mins], 'Start', false, minIndex);
    setupCarousel('endHourList', [...hours, ...hours, ...hours], 'End', true, hourIndex);
    setupCarousel('endMinuteList', [...mins, ...mins, ...mins], 'End', false, minIndex);
}

// Универсальная функция для часов/минут
function setupCarousel(listId, buffer, block, isHour, initialIndex = 0) {
    const list = document.getElementById(listId);
    list.innerHTML = '';

    buffer.forEach(v => {
        const div = document.createElement('div');
        div.textContent = v;
        list.appendChild(div);
    });

    const baseLen = buffer.length / 3;
    const startIndex = baseLen + initialIndex;
    scrollToCenter(list, startIndex);

    if (isHour) selHour(block, buffer[startIndex]);
    else selMin(block, buffer[startIndex]);

    updateDisplay(block);

    list.addEventListener('scroll', () => {
        clearTimeout(list._t);
        list._t = setTimeout(() => {
            const selectedValue = centerAndMagnet(list);
            if (isHour) selHour(block, selectedValue);
            else selMin(block, selectedValue);
            updateDisplay(block);

            const children = list.children;
            const selIndex = Array.from(children).findIndex(ch => ch.classList.contains('selected'));
            if (selIndex < baseLen / 2 || selIndex > baseLen * 2 + baseLen / 2) {
                const offset = selIndex % baseLen;
                scrollToCenter(list, baseLen + offset);
            }
        }, 100);
    });
}


// Центрирует ближайший к середине элемент, возвращает его текст
function centerAndMagnet(list) {
    const items = Array.from(list.children);
    const rect = list.getBoundingClientRect();
    const midY = rect.top + list.clientHeight/2;
    let closest, dist = Infinity;

    items.forEach(item => {
        const r = item.getBoundingClientRect();
        const d = Math.abs((r.top + r.height/2) - midY);
        item.classList.remove('selected');
        if (d < dist) {
            dist = d;
            closest = item;
        }
    });
    if (closest) {
        closest.classList.add('selected');
        // сразу «прилипает» к центру
        closest.scrollIntoView({ block: 'center', behavior: 'auto' });
        return closest.textContent;
    }
    return '';
}

// Скроллит элемент list до child[index]
function scrollToCenter(listOrId, index) {
    const list = typeof listOrId === 'string' ? document.getElementById(listOrId) : listOrId;
    const item = list.children[index];
    if (item) {
        list.scrollIntoView({ block: 'start', inline: 'nearest' }); // сброс позиции
        item.scrollIntoView({ block: 'center', behavior: 'auto' });
        list.querySelectorAll('div').forEach(d => d.classList.remove('selected'));
        item.classList.add('selected');
    }
}

// Установить выбранный час/минуту
function selHour(block, value) {
    if (block === 'Start') selHourStart = value;
    else selHourEnd = value;
}
function selMin(block, value) {
    if (block === 'Start') selMinStart = value;
    else selMinEnd = value;
}

// Обновить текстовые дисплеи
function updateDisplay(block) {
    const h = (block==='Start'? selHourStart: selHourEnd).padStart(2,'0');
    const m = (block==='Start'? selMinStart : selMinEnd).padStart(2,'0');
    document.getElementById('display' + block + 'Time').textContent = `${h}:${m}`;
}

// Подтверждение выбора
function confirmTime() {
    document.getElementById('taskStartTime').value = document.getElementById('displayStartTime').textContent;
    document.getElementById('taskEndTime').value   = document.getElementById('displayEndTime').textContent;
    closeTimeModal();
}