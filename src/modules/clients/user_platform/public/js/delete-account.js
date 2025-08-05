document.addEventListener('DOMContentLoaded', () => {
    const btnOpen = document.getElementById('delete-request-btn');
    const modal = document.getElementById('delete-modal');
    const btnSend = document.getElementById('send-code');
    const btnConfirm = document.getElementById('confirm-delete-btn');
    const input = document.getElementById('delete-code-input');
    const errorP = document.getElementById('delete-error');
    const codeSection = document.getElementById('code-section');

    // Открыть модалку
    btnOpen.addEventListener('click', () => {
        modal.classList.add('show');
        btnSend.style.display = '';
        codeSection.style.display = 'none';
        btnConfirm.disabled = true;
        input.value = '';
        errorP.style.display = 'none';
    });

    document.getElementById('delete-close-btn').addEventListener('click', () => modal.classList.remove('show'));
    modal.addEventListener('click', e => {
        if (e.target === modal) modal.classList.remove('show');
    });


    // Отправить код на почту
    btnSend.addEventListener('click', async () => {
        // const emailVal = document.getElementById('delete-email').value;

        const payload = new FormData();
        payload.append('email', document.getElementById('delete-email').value);

        const res = await fetch('/delete/request', {
            method: 'POST',
            body: payload,
            credentials: 'same-origin'
        });
        if (res.ok) {
            btnSend.style.display = 'none';
            codeSection.style.display = 'block';
            showNotification('Код отправлен. Проверьте почту.');
        } else {
            const err = await res.json();
            errorP.textContent = err.detail || 'Не удалось отправить код. Проверьте e-mail.';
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
