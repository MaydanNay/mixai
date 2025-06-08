document.addEventListener("DOMContentLoaded", function () {
    const addButton = document.getElementById("add-schedule");
    const container = document.getElementById("schedule-container");
    container.addEventListener("click", e => {
        if (e.target.classList.contains("delete-schedule-btn")) {
            e.target.closest(".schedule-row").remove();
        }
    });

    let index = 2; // Счётчик для уникальности name'ов

    addButton.addEventListener("click", function () {
        const row = document.createElement("div");
        row.className = "schedule-row";

        // Для абсолютного позиционирования элементов внутри строки
        row.style.position = "relative";

        // Создание блока выбора дней
        const dayRange = document.createElement("div");
        dayRange.className = "day-range";

        const dayStart = document.createElement("select");
        dayStart.name = `schedule[${index}].day_start`;
        dayStart.className = "day-start";
        dayStart.innerHTML = createDayOptions("ПН");

        const dash1 = document.createElement("span");
        dash1.textContent = "-";

        const dayEnd = document.createElement("select");
        dayEnd.name = `schedule[${index}].time_end`;
        dayEnd.className = "day-end";
        dayEnd.innerHTML = createDayOptions("ПТ");

        dayRange.appendChild(dayStart);
        dayRange.appendChild(dash1);
        dayRange.appendChild(dayEnd);

        // Создание блока выбора времени
        const timeRange = document.createElement("div");
        timeRange.className = "time-range";

        const timeStart = document.createElement("input");
        timeStart.type = "time";
        timeStart.name = `time_start_${index}`;
        timeStart.className = "time-start";
        timeStart.value = "10:00";

        const dash2 = document.createElement("span");
        dash2.textContent = "-";

        const timeEnd = document.createElement("input");
        timeEnd.type = "time";
        timeEnd.name = `time_end_${index}`;
        timeEnd.className = "time-end";
        timeEnd.value = "22:00";

        timeRange.appendChild(timeStart);
        timeRange.appendChild(dash2);
        timeRange.appendChild(timeEnd);

        // Собираем строку: сначала блок дней, затем двоеточие, потом блок времени
        row.appendChild(dayRange);
        const colonSpan = document.createElement("span");
        colonSpan.textContent = ":";
        row.appendChild(colonSpan);
        row.appendChild(timeRange);

        // Создаем маленький крестик для удаления строки
        const deleteBtn = document.createElement("button");
        deleteBtn.type = "button";
        deleteBtn.className = "delete-schedule-btn";
        deleteBtn.textContent = "✕";
        deleteBtn.addEventListener("click", function () {
            row.remove();
        });

        row.appendChild(deleteBtn);

        // Вставляем строку ПЕРЕД кнопкой «Добавить график», чтобы кнопка была внизу
        container.insertBefore(row, addButton);

        index++;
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
});


// document.addEventListener("DOMContentLoaded", function () {

//   // Обработчик для добавления нового номера телефона
//   const addPhoneBtn = document.getElementById("add-phone");
//   const phoneContainer = document.getElementById("phone-container");
//   let phoneIndex = 2; // Начинаем нумерацию с 2 (так как основной номер уже есть)

//   addPhoneBtn.addEventListener("click", function () {
//     const newPhoneInput = document.createElement("input");
//     newPhoneInput.type = "text";
//     newPhoneInput.name = `business_phone_${phoneIndex}`;
//     newPhoneInput.placeholder = "Введите номер телефона";
//     newPhoneInput.required = true;
//     // Если у основного поля есть класс, можно его добавить:
//     newPhoneInput.className = "phone-input";
    
//     // Добавляем новое поле в контейнер
//     phoneContainer.appendChild(newPhoneInput);
//     phoneIndex++;
//   });

//   // Обработчик для добавления новой ссылки
//   const addLinkBtn = document.getElementById("add-link");
//   const linksContainer = document.getElementById("links-container");
//   let linkIndex = 2; // Начинаем с 2, так как первые ссылки уже есть

//   addLinkBtn.addEventListener("click", function () {
//     const newLinkInput = document.createElement("input");
//     newLinkInput.type = "url";
//     newLinkInput.name = `business_link_${linkIndex}`;
//     newLinkInput.placeholder = "Введите ссылку";
//     newLinkInput.required = true;
//     newLinkInput.className = "link-input";

//     // Добавляем новое поле в контейнер
//     linksContainer.appendChild(newLinkInput);
//     linkIndex++;
//   });
// });
