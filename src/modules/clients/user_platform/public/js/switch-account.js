document.addEventListener('DOMContentLoaded', () => {
    const btnSwitch = document.getElementById('account-switch-button');
    const drawer = document.getElementById('account-drawer');
    const overlay = document.getElementById('drawer-overlay');
    const accountList = drawer.querySelector('.account-list');
    // const actionsPanel = drawer.querySelector('#account-actions');
    // const actionsTitle = drawer.querySelector('#actions-title');
    // const btnRegister = drawer.querySelector('#btn-register');
    // const btnLogin = drawer.querySelector('#btn-login');

    let isAnimating = false;

    function openAll() {
        drawer.classList.add('open');
        btnSwitch.classList.add('open');
        overlay.classList.add('open');
    }

    function closeAll() {
        drawer.classList.remove('open');
        btnSwitch.classList.remove('open');
        overlay.classList.remove('open');
        accountList.style.display = '';
        // actionsPanel.style.display = 'none';
    }

    btnSwitch.addEventListener('click', (e) => {
        if (isAnimating) return;
        e.stopPropagation();
        isAnimating = true;
        drawer.classList.contains('open') ? closeAll() : openAll();
        setTimeout(() => { isAnimating = false; }, 350);
    });

    // Закрытие по клику вне или на overlay
    overlay.addEventListener('click', closeAll);
    document.addEventListener('click', (e) => {
        if (drawer.classList.contains('open') && !drawer.contains(e.target) && e.target !== btnSwitch) {
            closeAll();
        }
    });

    // Функции открытия/закрытия модалок
    function openAddUser() { document.getElementById('modal-add-user').style.display = 'flex'; }
    function closeAddUser() { document.getElementById('modal-add-user').style.display = 'none'; }
    function openAddBiz()  { document.getElementById('modal-add-biz').style.display  = 'flex'; }
    function closeAddBiz()  { document.getElementById('modal-add-biz').style.display  = 'none'; }

    // Вешаем обработчики на кнопки «Добавить»
    document.getElementById('add-personal')
        .addEventListener('click', e => { e.stopPropagation(); openAddUser(); });
    document.getElementById('add-business')
        .addEventListener('click', e => { e.stopPropagation(); openAddBiz(); });

    // Закрытие модалок при клике вне формы или по кнопке Отмена
    document.getElementById('modal-add-user')
        .addEventListener('click', e => { if (e.target.id === 'modal-add-user') closeAddUser(); });
    document.getElementById('modal-add-biz')
        .addEventListener('click', e => { if (e.target.id === 'modal-add-biz') closeAddBiz(); });

    // Обработчики для кнопок «Отмена» внутри форм
    document.querySelector('#modal-add-user .modal-content button[type="button"]')
        .addEventListener('click', closeAddUser);
    document.querySelector('#modal-add-biz .modal-content button[type="button"]')
        .addEventListener('click', closeAddBiz);
        
    // // Показать панель регистрации/логина
    // function showActions(type) {
    //     accountList.style.display = 'none';
    //     actionsPanel.style.display = 'block';
    //     actionsTitle.textContent = type === 'personal' ? 'Личный аккаунт' : 'Бизнес-аккаунт';
    //     if (type === 'personal') {
    //         btnLogin.onclick = () => window.location.href = '/login';
    //         btnRegister.onclick = () => window.location.href = '/register';
    //     } else {
    //         btnLogin.onclick = () => window.location.href = '/business/login';
    //         btnRegister.onclick = () => window.location.href = '/business/register';
    //     }
    // }
    // document.getElementById('add-personal').addEventListener('click', (e) => { e.stopPropagation(); showActions('personal'); });
    // document.getElementById('add-business').addEventListener('click', (e) => { e.stopPropagation(); showActions('business'); });

    drawer.querySelectorAll('.account-entry').forEach(div => {
        if (div.classList.contains('add-entry')) return;
        div.addEventListener('click', async (e) => {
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
                console.error('Switch account error:', err);
                alert('Не удалось переключить аккаунт. Попробуйте позже.');
            }
        });
    });
});
