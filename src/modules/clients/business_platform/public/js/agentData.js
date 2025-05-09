document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('business-data-form');

    // Добавление нового телефона
    document.getElementById('add-phone').addEventListener('click', () => {
        const phoneContainer = document.getElementById('phone-container');
        const newPhoneInput = document.createElement('input');
        newPhoneInput.type = 'text';
        newPhoneInput.name = 'business_phone';
        newPhoneInput.placeholder = 'Введите номер телефона';
        phoneContainer.appendChild(newPhoneInput);
    });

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

//     // Обработка отправки формы
//     form.addEventListener('submit', async e => {
//         e.preventDefault();

//         const data = {};

//         // Основные данные
//         data.business_name = form.business_name.value;
//         data.business_niche = form.business_niche.value;
//         data.business_address = form.business_address.value;
//         data.business_description = form.business_description.value;

//         // График работы
//         data.schedule = [];
//         document.querySelectorAll('#schedule-container .schedule-row').forEach(row => {
//             const dayStart = row.querySelector('.day-start').value;
//             const dayEnd = row.querySelector('.day-end').value;
//             const timeStart = row.querySelector('.time-start').value;
//             const timeEnd = row.querySelector('.time-end').value;
//             data.schedule.push({ dayStart, dayEnd, timeStart, timeEnd });
//         });

//         // Способы оплаты
//         data.payment = [];
//         document.querySelectorAll('.payment-options input[type="checkbox"]:checked')
//             .forEach(chk => data.payment.push(chk.value));

//         // Способы доставки
//         data.delivery = [];
//         document.querySelectorAll('.delivery-options input[type="checkbox"]:checked')
//             .forEach(chk => data.delivery.push(chk.value));

//         // Телефоны
//         data.phones = [];
//         document.querySelectorAll('#phone-container input[name="business_phone"]')
//             .forEach(inp => { if (inp.value.trim()) data.phones.push(inp.value.trim()); });

//         // Ссылки
//         data.links = [];
//         document.querySelectorAll('#links-container .link-row').forEach(row => {
//             const type = row.querySelector('.link-type').value;
//             const url = row.querySelector('input[name="link_url"]').value.trim();
//             if (url) data.links.push({ type, url });
//         });

//         console.log('Собранные данные:', data);

//         // Отправка данных
//         try {
//             const res = await fetch(form.action, {
//                 method: form.method.toUpperCase(),
//                 headers: { 'Content-Type': 'application/json' },
//                 body: JSON.stringify(data),
//             });
//             if (!res.ok) throw new Error(res.status);
//             window.location.href = '/agent/dashboard';
//         } catch (err) {
//             console.error('Ошибка сохранения:', err);
//             alert('Не удалось сохранить данные.');
//         }
//     });
// });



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

    console.log('Payload:', data);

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
