document.addEventListener('DOMContentLoaded', () => {
    const btnOpen = document.getElementById('delete-request-btn');
    const modal = document.getElementById('delete-modal');
    const btnSend = document.getElementById('send-delete-code-btn');
    const btnConfirm = document.getElementById('confirm-delete-btn');
    const input = document.getElementById('delete-code-input');
    const errorP = document.getElementById('delete-error');

    // Открыть модалку
    btnOpen.addEventListener('click', () => {
        modal.classList.add('show');
        btnSend.style.display = '';
        document.getElementById('code-section').style.display = 'none';

        btnConfirm.disabled = true;
        input.value = '';
        errorP.style.display = 'none';
    });

    document.getElementById('delete-close-btn')
        .addEventListener('click', () => modal.classList.remove('show'));
    modal.addEventListener('click', e => {
        if (e.target === modal) modal.classList.remove('show');
    });


    // Отправить код на почту
    btnSend.addEventListener('click', async () => {
        const emailVal = document.getElementById('delete-email').value;

        const res = await fetch('/delete/request', { 
            method: 'POST' 
        });
        if (res.ok) {
            btnSend.style.display = 'none';
            document.getElementById('code-section').style.display = 'block';
            showNotification('Код отправлен. Проверьте почту.');
        } else {
            errorP.textContent = 'Не удалось отправить код. Проверьте e-mail.';
            errorP.style.display = 'block';
            showNotification('Не удалось отправить код.');
        }
    });

    // Активировать кнопку подтв. после ввода 6 цифр
    input.addEventListener('input', () => {
        btnConfirm.disabled = input.value.length !== 6;
    });

    // Подтверждение удаления
    btnConfirm.addEventListener('click', async () => {
        const form = new FormData();
        form.append('code', input.value);
        const res = await fetch('/delete/confirm', {
            method: 'POST',
            body: form,
            credentials: 'same-origin'
        });


        if (res.redirected) {
            window.location = res.url;
            return;
        }
        if (!res.ok) {
            const err = await res.json();
            errorP.textContent = err.detail || 'Ошибка';
            errorP.style.display = 'block';
            showNotification('Неверный код или срок истёк. Попробуйте снова.');
        }
    });
});
