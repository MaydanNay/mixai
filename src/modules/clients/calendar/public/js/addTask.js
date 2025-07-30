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
}

function renderAllTasks() {
    const container = document.getElementById('tasksContainer');
    container.innerHTML = '';

    // Перебираем даты в порядке возрастания
    const dates = Object.keys(tasksByDate).sort();
    dates.forEach(date => renderTasksList(tasksByDate[date], date));

        // tasksByDate[date].forEach((task, index) => {
        //     const taskEl = document.createElement('div');
        //     taskEl.className = 'task-item';
        //     taskEl.dataset.date  = date;
        //     taskEl.dataset.index = index;
        //     if (task.expanded) taskEl.classList.add('expanded');

            // // Статус (кружок)
            // const statusEl = document.createElement('div');
            // statusEl.className = 'task-status';
            // if (task.status === 'done') statusEl.classList.add('done');
            // if (task.status === 'expired') statusEl.classList.add('expired');
            // statusEl.onclick = e => {
            //     e.stopPropagation();
            //     toggleTaskStatus(date, index);
            // };

            // // Собираем классы для статуса
            // let statusClass = '';
            // if (task.status === 'done')    statusClass = ' done';
            // else if (task.status === 'expired') statusClass = ' expired';

            // // Детали задачи
            // const detailsEl = document.createElement('div');
            // detailsEl.className = 'task-details';

            // // Название + время
            // const titleEl = document.createElement('div');
            // titleEl.className = 'task-title';
            // titleEl.textContent = task.title;

            // const timeEl = document.createElement('div');
            // timeEl.className = 'task-time';
            // timeEl.textContent = `${task.start_time} – ${task.end_time || ''}`;

            // const titleTimeWrapper = document.createElement('div');
            // titleTimeWrapper.className = 'task-title-wrapper';
            // titleTimeWrapper.appendChild(titleEl);
            // titleTimeWrapper.appendChild(timeEl);
            // detailsEl.appendChild(titleTimeWrapper);

            // if (task.description) {
            //     const descriptionEl = document.createElement('div');
            //     descriptionEl.className = 'task-description';
            //     descriptionEl.textContent = task.description;
            //     detailsEl.appendChild(descriptionEl);
            // }

            // // Вставляем статус и детали в taskEl
            // taskEl.appendChild(statusEl);
            // taskEl.appendChild(detailsEl);

            // // Меню «три точки»
            // if (task.expanded) {
            //     const menuEl = document.createElement('div');
            //     menuEl.className = 'task-menu';

            //     const popupEl = document.createElement('div');
            //     popupEl.className = 'task-menu-popup';
            //     popupEl.style.display = 'none';

            //     const editBtn = document.createElement('button');
            //     editBtn.innerHTML = `<span class="popup-text edit-text">Редактировать</span>
            //         <img src="/common/images/edit.svg" class="popup-icon">`;
            //     editBtn.onclick = e => {
            //         e.stopPropagation();
            //         editTask(date, index);
            //     };

            //     const deleteBtn = document.createElement('button');
            //     deleteBtn.innerHTML = `<span class="popup-text delete-text">Удалить</span>
            //         <img src="/common/images/delete.svg" class="popup-icon">`;
            //     deleteBtn.onclick = e => {
            //         e.stopPropagation();
            //         deleteTask(date, index);
            //     };

            //     popupEl.appendChild(editBtn);
            //     popupEl.appendChild(deleteBtn);
            //     document.body.appendChild(popupEl);

            //     menuEl.onclick = e => {
            //         e.stopPropagation();
            //         const isVisible = popupEl.style.display === 'block';

            //         // Закрываем все попапы и снимаем все размытия
            //         document.querySelectorAll('.task-menu-popup').forEach(p => {
            //             p.style.display = 'none';
            //             p.classList.remove('visible');
            //         });
            //         document.querySelectorAll('.task-item.blurred').forEach(el => {
            //             el.classList.remove('blurred');
            //         });

            //         if (!isVisible) {
            //             popupEl.style.display = 'block';
            //             popupEl.classList.add('visible');
            //             taskEl.classList.add('blurred');

            //             const rect = menuEl.getBoundingClientRect();
            //             popupEl.style.position = 'absolute';
            //             popupEl.style.top = `${window.scrollY + rect.bottom + 4}px`;
            //             popupEl.style.left = `${window.scrollX + rect.right - popupEl.offsetWidth}px`;
            //         } else {
            //             popupEl.style.display = 'none';
            //             taskEl.classList.remove('blurred');
            //         }
            //     };
            //     taskEl.appendChild(menuEl);
            // }

            // // 4) Клик по задаче — разворот/сворачивание
            // taskEl.onclick = e => {
            //     if (e.target.closest('.task-status') || e.target.closest('.task-menu')) return;
            //     task.expanded = !task.expanded;
            //     renderAllTasks();
            // };

            // // Собираем классы для статуса
    //         let statusClass = '';
    //         if (task.status === 'done') statusClass = ' done';
    //         else if (task.status === 'expired') statusClass = ' expired';
            
    //         taskEl.innerHTML = `
    //             <div class="task-status${statusClass}"></div>
    //             <div class="task-details">
    //                 <div class="task-title-wrapper">
    //                     <div class="task-title">${task.title}</div>
    //                     <div class="task-time">
    //                         ${task.start_time}${task.end_time ? ' – ' + task.end_time : ''}
    //                     </div>
    //                 </div>
    //                 ${task.description ? `<div class="task-description">${task.description}</div>` : ''}
    //             </div>
    //             ${task.expanded ? `
    //                 <div class="task-menu">
    //                     <div class="task-menu-popup">
    //                         <button class="edit-btn">Редактировать</button>
    //                         <button class="delete-btn">Удалить</button>
    //                     </div>
    //                 </div>
    //             ` : ''}
    //         `;
    //         container.appendChild(taskEl);
    //     });
    // });
}

// Закрытие меню по клику вне его
// if (!window._calendarOutsideClickListener) {
//     document.addEventListener('click', e => {
//         if (!e.target.closest('.task-menu') && !e.target.closest('.task-menu-popup')) {
//             document.querySelectorAll('.task-menu-popup').forEach(p => p.style.display = 'none');
//             document.querySelectorAll('.task-item.blurred').forEach(el => el.classList.remove('blurred'));
//         }
//     });
//     window._calendarOutsideClickListener = true;
// }
if (!window._calendarOutsideClickListener) {
    document.addEventListener('click', e => {
        // если клик вне меню и вне иконки меню
        if (!e.target.closest('.task-menu') && !e.target.closest('.task-menu-popup')) {
        // просто убираем у всех попапов класс visible
        document.querySelectorAll('.task-menu-popup.visible').forEach(p => {
            p.classList.remove('visible');
        });
        document.querySelectorAll('.task-item.blurred').forEach(el => {
            el.classList.remove('blurred');
        });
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
    renderAllTasks();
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