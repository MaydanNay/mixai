document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('business-data-form');

    // Обработка кнопки "Ниша бизнеса"
    const nicheBtn = document.getElementById('business_niche_btn');
    const nicheList = document.getElementById('business_niche_list');
    const nicheInput = document.getElementById('business_niche');

    // nicheBtn.addEventListener('click', () => {
    //     nicheList.classList.toggle('show'); // Показать/скрыть список
    // });

    // nicheList.addEventListener('click', (e) => {
    //     if (e.target.tagName === 'LI') {
    //         const value = e.target.getAttribute('data-value');
    //         nicheBtn.querySelector('.btn-text').textContent = e.target.textContent; // Обновить текст кнопки
    //         nicheInput.value = value; // Обновить скрытое поле
    //         nicheList.classList.remove('show'); // Скрыть список после выбора
    //     }
    // });

    // // Закрытие списка при клике вне его
    // document.addEventListener('click', (e) => {
    //     if (!nicheBtn.contains(e.target) && !nicheList.contains(e.target)) {
    //         nicheList.classList.remove('show');
    //     }
    // });

    // // Обработка кнопки "Добавить график"
    // const addScheduleBtn = document.getElementById('add-schedule');
    // const scheduleContainer = document.getElementById('schedule-container');

    // addScheduleBtn.addEventListener('click', () => {
    //     const newScheduleRow = document.createElement('div');
    //     newScheduleRow.className = 'schedule-row';
    //     newScheduleRow.innerHTML = `
    //         <div class="day-range">
    //             <select name="day_start" class="day-start">
    //                 <option value="ПН">ПН</option>
    //                 <option value="ВТ">ВТ</option>
    //                 <option value="СР">СР</option>
    //                 <option value="ЧТ">ЧТ</option>
    //                 <option value="ПТ">ПТ</option>
    //                 <option value="СБ">СБ</option>
    //                 <option value="ВС">ВС</option>
    //             </select>
    //             <span>-</span>
    //             <select name="day_end" class="day-end">
    //                 <option value="ПН">ПН</option>
    //                 <option value="ВТ">ВТ</option>
    //                 <option value="СР">СР</option>
    //                 <option value="ЧТ">ЧТ</option>
    //                 <option value="ПТ">ПТ</option>
    //                 <option value="СБ">СБ</option>
    //                 <option value="ВС">ВС</option>
    //             </select>
    //         </div>
    //         <span>:</span>
    //         <div class="time-range">
    //             <input type="time" name="time_start" class="time-start">
    //             <span>-</span>
    //             <input type="time" name="time_end" class="time-end">
    //         </div>
    //     `;
    //     scheduleContainer.insertBefore(newScheduleRow, addScheduleBtn); // Вставляем перед кнопкой
    // });

    // // Добавление нового телефона
    // document.getElementById('add-phone').addEventListener('click', () => {
    //     const phoneContainer = document.getElementById('phone-container');
    //     const newPhoneInput = document.createElement('input');
    //     newPhoneInput.type = 'text';
    //     newPhoneInput.name = 'business_phone';
    //     newPhoneInput.placeholder = 'Введите номер телефона';
    //     phoneContainer.appendChild(newPhoneInput);
    // });

    // Добавление новой ссылки
    document.getElementById('add-link').addEventListener('click', () => {
        const linksContainer = document.getElementById('links-container');
        const newLinkRow = document.createElement('div');
        newLinkRow.className = 'link-row';
        newLinkRow.innerHTML = `
            <select name="link_type" class="link-type">
                <option value="instagram">Instagram</option>
                <option value="whatsapp">WhatsApp</option>
                <option value="telegram">Telegram</option>
                <option value="website">Сайт</option>
                <option value="other">Другое</option>
            </select>
            <input type="url" name="link_url" placeholder="Введите ссылку" required>
        `;
        linksContainer.appendChild(newLinkRow);
    });

    form.addEventListener('submit', async e => {
        e.preventDefault();

        // Собираем базовые поля
        const data = {
            business_name:        form.business_name.value,
            business_niche:       form.business_niche.value,
            business_address:     form.business_address.value,
            business_description: form.business_description.value,
            payment: [], delivery: [], phones: [], links: [], schedule: []
        };

        // Расписание
        document.querySelectorAll('.schedule-row').forEach(row => {
            data.schedule.push({
                day_start:  row.querySelector('.day-start').value,
                day_end:    row.querySelector('.day-end').value,
                time_start: row.querySelector('.time-start').value,
                time_end:   row.querySelector('.time-end').value,
            });
        });

        // Оплата и доставка
        document.querySelectorAll('.payment-options input:checked')
                .forEach(i => data.payment.push(i.value));
        document.querySelectorAll('.delivery-options input:checked')
                .forEach(i => data.delivery.push(i.value));

        // Телефоны
        data.phones = Array.from(
            document.querySelectorAll('#phone-container input[name="business_phone"]'),
            i => i.value.trim()
        ).filter(v => v);

        // Ссылки
        data.links = Array.from(
            document.querySelectorAll('#links-container .link-row'),
            row => ({
                type: row.querySelector('.link-type').value,
                url:  row.querySelector('input[name="link_url"]').value.trim(),
            })
        ).filter(l => l.url);

        // Отправка и логирование ошибок валидации
        const res = await fetch(form.action, {
            method: form.method.toUpperCase(),
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data),
        });

        const payload = await res.json();
        if (!res.ok) {
            console.error('Validation errors:', payload);
            alert('Ошибка валидации:\n' + JSON.stringify(payload.detail, null, 2));
            return;
        }

        // При успехе — перенаправляем
        window.location.href = '/agent/dashboard';
    });
});