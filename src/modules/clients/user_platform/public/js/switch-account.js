document.addEventListener('DOMContentLoaded', () => {
    const btnSwitch = document.getElementById('account-switch-button');
    const drawer = document.getElementById('account-drawer');
    const overlay = document.getElementById('drawer-overlay');
    const accountList = drawer.querySelector('.account-list');
    const actionsPanel = drawer.querySelector('#account-actions');
    const actionsTitle = drawer.querySelector('#actions-title');
    const btnRegister = drawer.querySelector('#btn-register');
    const btnLogin = drawer.querySelector('#btn-login');

    let isAnimating = false;

    function openDrawer() {
        drawer.classList.add('open');
        btnSwitch.classList.add('open');
        overlay.classList.add('open');
    }

    function closeDrawer() {
        drawer.classList.remove('open');
        btnSwitch.classList.remove('open');
        overlay.classList.remove('open');
        accountList.style.display = '';
        actionsPanel.style.display = 'none';
    }

    btnSwitch.addEventListener('click', e => {
        if (isAnimating) return;
        e.stopPropagation();
        isAnimating = true;
        drawer.classList.contains('open') ? closeDrawer() : openDrawer();
        setTimeout(() => { isAnimating = false; }, 350);
    });

    // Закрытие по клику вне или на overlay
    overlay.addEventListener('click', closeDrawer);
    document.addEventListener('click', e => {
        if (drawer.classList.contains('open') && !drawer.contains(e.target) && e.target !== btnSwitch) {
            closeDrawer();
        }
    });

    // Показываем панель «Войти / Зарегистрироваться»
    function showActions(type) {
        accountList.style.display = 'none';
        actionsPanel.style.display = 'block';
        actionsTitle.textContent = type === 'personal' ? 'Добавить личный аккаунт' : 'Добавить бизнес-аккаунт';

        // Выбираем правильные пути для входа/регистрации
        const loginPath = type === 'personal' ? '/login' : '/business/login';
        const registerPath = type === 'personal' ? '/register' : '/business/register';
        const suffix = window.MAIN_USER_ID ? `?main_user_id=${window.MAIN_USER_ID}` : '';
            
        btnLogin.onclick = () => window.location.href = loginPath + suffix;
        btnRegister.onclick = () => window.location.href = registerPath + suffix;
    }
    document.getElementById('add-personal').addEventListener('click', e => { e.stopPropagation(); showActions('personal'); });
    document.getElementById('add-business').addEventListener('click', e => { e.stopPropagation(); showActions('business'); });

    // Переключение между существующими аккаунтами
    drawer.querySelectorAll('.account-entry').forEach(div => {
        if (div.classList.contains('add-entry')) return;
        div.addEventListener('click', async e => {
            e.stopPropagation()
            
            const role = div.dataset.role;
            const url = role === 'user' ? '/profile/switch-user' : '/profile/switch-business';
            try {
                const res = await fetch(url, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    credentials: 'same-origin',
                    body: JSON.stringify({ id: div.dataset.id })
                });
                if (!res.ok) throw new Error(`HTTP ${res.status}`);
                window.location.href = role === 'business' ? '/business/profile' : '/profile';
            } catch (err) {
                showNotification('Не удалось переключить аккаунт. Попробуйте позже.');
            }
        });
    });
});
