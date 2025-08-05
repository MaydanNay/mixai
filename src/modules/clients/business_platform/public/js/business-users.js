document.addEventListener('DOMContentLoaded', () => {
    const modal = document.getElementById('user-widget-modal');
    const closeBtn = modal.querySelector('.modal-close');
    const goBtn = modal.querySelector('#widget-go');
    const disableBtn = modal.querySelector('#widget-disable');

    // функции для открытия / закрытия
    function openModal() { modal.style.display = 'flex'; }
    function closeModal() { modal.style.display = 'none'; }

    closeBtn.addEventListener('click', closeModal);
    modal.addEventListener('click', e => {
        if (e.target === modal) closeModal();
    });

    // при клике на элемент списка
    document.querySelectorAll('.current-users-section .user-entry').forEach(entry => {
        entry.addEventListener('click', async e => {
            if (e.target.closest('.remove-user-form')) return;

            const userId = entry.querySelector('input[name="user_id"]').value;
            try {
                const res = await fetch(`/business/users/${userId}/json`);
                if (!res.ok) throw new Error('Ошибка загрузки данных');
                const data = await res.json();

                // заполняем виджет
                modal.querySelector('.widget-cover').style.backgroundImage = `url('${data.cover_image}')`;
                modal.querySelector('.widget-avatar').src = data.avatar_url;
                modal.querySelector('.widget-username').textContent = data.username;
                modal.querySelector('.widget-phone').textContent = data.phone;
                modal.querySelector('.widget-email').textContent = data.email;
                modal.querySelector('.widget-city').textContent = data.city;

                // задаём ссылки для кнопок
                goBtn.onclick = () => window.location.href = `/user/${userId}`;
                disableBtn.onclick = () => {
                    if (confirm('Запретить доступ этому пользователю?')) {
                        fetch(`/business/users/${userId}/disable`, { 
                            method: 'POST' 
                        })
                        .then(r => {
                            if (r.ok) {
                                showNotification('Доступ запрещён');
                                closeModal();
                                entry.remove();
                            } else {
                            showNotification('Не удалось запретить доступ');
                            }
                        });
                    }
                };
                openModal();
            } catch (err) {
                console.error(err);
                showNotification('Не удалось загрузить данные пользователя');
            }
        });
    });
});
