document.addEventListener('DOMContentLoaded', () => {
    const userWidgetModal = document.getElementById('user-widget-modal');
    const addUserModal = document.getElementById('add-user-modal');
    const addUserBtn = document.getElementById('add-user-button');

    let lastFocusedElement = null;

    function showModal(modal, opener = null) {
        if (!modal) return;
        lastFocusedElement = opener || document.activeElement;
        modal.classList.add('show');
        modal.setAttribute('aria-hidden', 'false');
        const focusable = modal.querySelector('input, select, textarea, button');
        if (focusable) focusable.focus();
        document.addEventListener('keydown', escHandler);
    }

    function hideModal(modal) {
        if (!modal) return;
        modal.classList.remove('show');
        modal.setAttribute('aria-hidden', 'true');
        document.removeEventListener('keydown', escHandler);
        if (lastFocusedElement && typeof lastFocusedElement.focus === 'function') {
            lastFocusedElement.focus();
        }
        lastFocusedElement = null;
        const form = modal.querySelector('form');
        if (form) {
            form.reset();
            const err = modal.querySelector('.form-error');
            if (err) { err.style.display = 'none'; err.textContent = ''; }
            const submit = modal.querySelector('button[type="submit"]');
            if (submit) submit.disabled = false;
        }
    }

    function escHandler(e) {
        if (e.key === 'Escape' || e.key === 'Esc') {
            const open = document.querySelector('.modal.show');
            if (open) hideModal(open);
        }
    }

    // close buttons и click outside
    document.querySelectorAll('.modal').forEach(modal => {
        modal.querySelectorAll('.modal-close').forEach(btn => {
            btn.addEventListener('click', () => hideModal(modal));
        });
        modal.addEventListener('click', (e) => {
            if (e.target === modal) hideModal(modal);
        });
    });

    // --- Обработка списка пользователей: делегируем клики на entries ---
    document.querySelectorAll('.current-users-section .user-entry').forEach(entry => {
        entry.addEventListener('click', async (e) => {
            if (e.target.closest('.remove-user-form') || e.target.closest('button') || e.target.matches('a')) return;

            const hidden = entry.querySelector('input[name="user_id"]');
            if (!hidden) return;
            const userId = hidden.value;
            try {
                const res = await fetch(`/business/users/${userId}/json`);
                if (!res.ok) throw new Error('fetch error');
                const data = await res.json();

                // Заполняем виджет (без выбросов, с дефолтами)
                userWidgetModal.querySelector('.widget-cover').style.backgroundImage = data.cover_image ? `url('${data.cover_image}')` : '';
                const avatar = userWidgetModal.querySelector('.widget-avatar');
                if (avatar) avatar.src = data.avatar_url || '/common/images/default-avatar.svg';
                userWidgetModal.querySelector('.widget-username').textContent = data.username || '';
                userWidgetModal.querySelector('.widget-phone').textContent = data.phone || '';
                userWidgetModal.querySelector('.widget-email').textContent = data.email || '';
                userWidgetModal.querySelector('.widget-city').textContent = data.city || '';

                // кнопки
                const goBtn = userWidgetModal.querySelector('#widget-go');
                const disableBtn = userWidgetModal.querySelector('#widget-disable');
                if (goBtn) {
                    goBtn.onclick = (ev) => { ev.stopPropagation(); window.location.href = `/user/${userId}`; };
                }
                if (disableBtn) {
                    disableBtn.onclick = (ev) => {
                        ev.stopPropagation();
                        if (!confirm('Запретить доступ этому пользователю?')) return;
                        fetch(`/business/users/${userId}/disable`, { method: 'POST' })
                        .then(r => {
                            if (r.ok) {
                                entry.remove();
                                hideModal(userWidgetModal);
                            } else {
                                showNotification('Не удалось запретить доступ');
                            }
                        }).catch(() => showNotification('Не удалось запретить доступ'));
                    };
                }
                showModal(userWidgetModal, entry);
            } catch (err) {
                console.error('Ошибка загрузки пользователя', err);
                showNotification('Не удалось загрузить данные пользователя');
            }
        });
    });

    // --- Кнопка "Добавить пользователя" ---
    if (addUserBtn && addUserModal) {
        addUserBtn.addEventListener('click', (e) => {
            e.preventDefault();
            showModal(addUserModal, addUserBtn);
        });
    }

    // --- Валидация и отправка формы добавления ---
    const addUserForm = document.getElementById('add-user-form');
    if (addUserForm) {
        addUserForm.addEventListener('submit', (e) => {
        const fullname = addUserForm.fullname.value.trim();
        const phone = addUserForm.phone.value.trim();
        const err = document.getElementById('add-user-error');

        if (!fullname || fullname.length < 2) {
            e.preventDefault();
            if (err) { err.textContent = 'Введите корректное ФИО (минимум 2 символа).'; err.style.display = 'block'; }
            return;
        }
        const phonePattern = /^[0-9+()\- \s]{6,30}$/;
        if (!phonePattern.test(phone)) {
            e.preventDefault();
            if (err) { err.textContent = 'Введите корректный телефонный номер.'; err.style.display = 'block'; }
            return;
        }

        // блокируем кнопку сабмита чтобы предотвратить двойной клик
        const submit = addUserForm.querySelector('button[type="submit"]');
        if (submit) submit.disabled = true;

        // Если нужен AJAX submit: можно сделать fetch POST и обработать JSON ошибки.
        // Сейчас оставляем стандартный POST (сервер редиректит), поэтому не меняем поведение.
        });

        // Кнопка "Отмена" внутри формы (уже имеет класс modal-close) — добавлю защиту от submit
        addUserForm.querySelectorAll('.modal-close').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            const modal = btn.closest('.modal');
            hideModal(modal);
        });
        });
    }

    // --- Обработка событий для динамических действий (например, если элементы добавляются позже) ---
    // В простом варианте можно слушать глобально клики по .remove-user-form кнопкам и т.д.
});
