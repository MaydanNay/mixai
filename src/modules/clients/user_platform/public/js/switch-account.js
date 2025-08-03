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

    function openAll() {
        drawer.classList.add('open');
        btnSwitch.classList.add('open');
        overlay.classList.add('open');
    }

    function closeAll() {
        drawer.classList.remove('open');
        btnSwitch.classList.remove('open');
        overlay.classList.remove('open');

        // Возвращаемся к списку аккаунтов при закрытии
        accountList.style.display = 'block';
        actionsPanel.style.display = 'none';
    }

    btnSwitch.addEventListener('click', () => {
        if (isAnimating) return;
        isAnimating = true;

        if (drawer.classList.contains('open')) {
            closeAll();
        } else {
            openAll();
        }

        setTimeout(() => {
            isAnimating = false;
        }, 350);
    });

    // Закрытие по клику вне или на overlay
    document.addEventListener('click', (e) => {
        if (overlay.contains(e.target)) {
            closeAll();
        } else if (
            drawer.classList.contains('open') && !drawer.contains(e.target) && !btnSwitch.contains(e.target)
        ) {
            closeAll();
        }
    });

    // Обработчики для "Добавить аккаунт"
    const setupActionPanel = (type) => {
        accountList.style.display = 'none';
        actionsPanel.style.display = 'block';

        if (type === 'personal') {
            actionsTitle.textContent = 'Личный аккаунт';
            btnRegister.onclick = () => window.location.href = '/register/personal';
            btnLogin.onclick = () => window.location.href = '/login/personal';
        } else if (type === 'business') {
            actionsTitle.textContent = 'Бизнес аккаунт';
            btnRegister.onclick = () => window.location.href = '/register/business';
            btnLogin.onclick = () => window.location.href = '/login/business';
        }
    };

    // после setupActionPanel…
    drawer.querySelectorAll('.account-entry').forEach(div => {
        if (!div.classList.contains('add-entry')) {
            div.addEventListener('click', async () => {
                const role = div.dataset.role;
                const url  = role === 'user' ? '/profile/switch-user' : '/profile/switch-business';
                // если нужно передать id:
                // await fetch(url, {
                //   method: 'POST',
                //   headers: {'Content-Type': 'application/json'},
                //   body: JSON.stringify({id: div.dataset.id}),
                //   credentials: 'same-origin'
                // });
                await fetch(url, { method: 'POST', credentials: 'same-origin' });
                window.location.reload();
            });
        }
    });


    document.getElementById('add-personal').addEventListener('click', () => {
        setupActionPanel('personal');
    });

    document.getElementById('add-business').addEventListener('click', () => {
        setupActionPanel('business');
    });
});
