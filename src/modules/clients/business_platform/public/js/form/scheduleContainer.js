document.addEventListener("DOMContentLoaded", function () {
    const addButton = document.getElementById("add-schedule");
    const container = document.getElementById("schedule-container");
    container.addEventListener("click", e => {
        if (e.target.classList.contains("delete-schedule-btn")) {
            e.target.closest(".schedule-row").remove();
        }
    });

        function createDayOptions(selectedValue) {
            const days = ["ПН", "ВТ", "СР", "ЧТ", "ПТ", "СБ", "ВС"];
            return days
            .map(
            (day) =>
                `<option value="${day}" ${
                    day === selectedValue ? "selected" : ""
                }>${day}</option>`
            )
            .join("");
        }

    let index = 2; // Счётчик для уникальности name'ов

    addButton.addEventListener("click", function () {
    const row = document.createElement("div");
    row.className = "schedule-row";
    row.style.position = "relative";

    const dayRange = document.createElement("div");
    dayRange.className = "day-range";

    const dayStart = document.createElement("select");
    dayStart.name = `schedule[${index}].day_start`;
    dayStart.className = "day-start";
    dayStart.innerHTML = createDayOptions("ПН");

    const dash1 = document.createElement("span");
    dash1.textContent = "-";

    const dayEnd = document.createElement("select");
    dayEnd.name = `schedule[${index}].day_end`; // Исправлено
    dayEnd.className = "day-end";
    dayEnd.innerHTML = createDayOptions("ПТ");

    dayRange.appendChild(dayStart);
    dayRange.appendChild(dash1);
    dayRange.appendChild(dayEnd);

    const timeRange = document.createElement("div");
    timeRange.className = "time-range";

    const timeStart = document.createElement("input");
    timeStart.type = "time";
    timeStart.name = `schedule[${index}].time_start`; // Исправлено
    timeStart.className = "time-start";
    timeStart.value = "10:00";

    const dash2 = document.createElement("span");
    dash2.textContent = "-";

    const timeEnd = document.createElement("input");
    timeEnd.type = "time";
    timeEnd.name = `schedule[${index}].time_end`; // Исправлено
    timeEnd.className = "time-end";
    timeEnd.value = "22:00";

    timeRange.appendChild(timeStart);
    timeRange.appendChild(dash2);
    timeRange.appendChild(timeEnd);

    row.appendChild(dayRange);
    const colonSpan = document.createElement("span");
    colonSpan.textContent = ":";
    row.appendChild(colonSpan);
    row.appendChild(timeRange);

    const deleteBtn = document.createElement("button");
    deleteBtn.type = "button";
    deleteBtn.className = "delete-schedule-btn";
    deleteBtn.textContent = "✕";
    row.appendChild(deleteBtn);

    container.insertBefore(row, addButton);
    index++;
});
});


    // addButton.addEventListener("click", function () {
    //     const row = document.createElement("div");
    //     row.className = "schedule-row";

    //     // Для абсолютного позиционирования элементов внутри строки
    //     row.style.position = "relative";

    //     // Создание блока выбора дней
    //     const dayRange = document.createElement("div");
    //     dayRange.className = "day-range";

    //     const dayStart = document.createElement("select");
    //     dayStart.name = `schedule[${index}].day_start`;
    //     dayStart.className = "day-start";
    //     dayStart.innerHTML = createDayOptions("ПН");

    //     const dash1 = document.createElement("span");
    //     dash1.textContent = "-";

    //     const dayEnd = document.createElement("select");
    //     dayEnd.name = `schedule[${index}].time_end`;
    //     dayEnd.className = "day-end";
    //     dayEnd.innerHTML = createDayOptions("ПТ");

    //     dayRange.appendChild(dayStart);
    //     dayRange.appendChild(dash1);
    //     dayRange.appendChild(dayEnd);

    //     // Создание блока выбора времени
    //     const timeRange = document.createElement("div");
    //     timeRange.className = "time-range";

    //     const timeStart = document.createElement("input");
    //     timeStart.type = "time";
    //     timeStart.name = `time_start_${index}`;
    //     timeStart.className = "time-start";
    //     timeStart.value = "10:00";

    //     const dash2 = document.createElement("span");
    //     dash2.textContent = "-";

    //     const timeEnd = document.createElement("input");
    //     timeEnd.type = "time";
    //     timeEnd.name = `time_end_${index}`;
    //     timeEnd.className = "time-end";
    //     timeEnd.value = "22:00";

    //     timeRange.appendChild(timeStart);
    //     timeRange.appendChild(dash2);
    //     timeRange.appendChild(timeEnd);

    //     // Собираем строку: сначала блок дней, затем двоеточие, потом блок времени
    //     row.appendChild(dayRange);
    //     const colonSpan = document.createElement("span");
    //     colonSpan.textContent = ":";
    //     row.appendChild(colonSpan);
    //     row.appendChild(timeRange);

    //     // Создаем маленький крестик для удаления строки
    //     const deleteBtn = document.createElement("button");
    //     deleteBtn.type = "button";
    //     deleteBtn.className = "delete-schedule-btn";
    //     deleteBtn.textContent = "✕";
    //     deleteBtn.addEventListener("click", function () {
    //         row.remove();
    //     });

    //     row.appendChild(deleteBtn);

    //     // Вставляем строку ПЕРЕД кнопкой «Добавить график», чтобы кнопка была внизу
    //     container.insertBefore(row, addButton);

    //     index++;
    // });
