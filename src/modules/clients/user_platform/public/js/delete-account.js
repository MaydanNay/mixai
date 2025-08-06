document.addEventListener('DOMContentLoaded', () => {
    const btnOpen = document.getElementById('delete-request-btn');
    const modal = document.getElementById('delete-modal');
    const btnConfirm = document.getElementById('confirm-delete-btn');
    const input = document.getElementById('delete-code-input');
    const errorP = document.getElementById('delete-error');
    const codeSection = document.getElementById('code-section');

    // Открываем модалку и показываем секцию ввода кода
    btnOpen.addEventListener('click', async () => {
        if (!confirm('Вы уверены, что хотите удалить аккаунт? Это будет необратимо.')) {
            return;
        }
        modal.classList.add('show');
        codeSection.style.display = 'none';
        errorP.style.display = 'none';
        btnConfirm.disabled = true;
        input.value = '';

        // Отправляем запрос на отправку кода
        const res = await fetch('/account/delete/request', {
            method: 'POST',
            credentials: 'same-origin'
        });
        const payload = await res.json();
        if (res.ok) {
            codeSection.style.display = 'block';
            document.getElementById('delete-modal-header').textContent = payload.masked_message;
            showNotification(payload.detail);
        } else {
            codeSection.style.display = 'none';
            console.log('Error detail:', payload.detail);
            errorP.textContent = payload.detail || 'Не удалось отправить код.';
            errorP.style.display = 'block';
            showNotification(payload.detail);
        }
    });

    // Закрытие модалки
    document.getElementById('delete-close-btn')
        .addEventListener('click', () => modal.classList.remove('show'));

    // Активировать кнопку подтв. после ввода 6 цифр
    input.addEventListener('input', () => {
        btnConfirm.disabled = input.value.length !== 6;
    });

    // Подтверждение удаления
    btnConfirm.addEventListener('click', async () => {
        const form = new FormData();
        form.append('code', input.value);

        const res = await fetch('/account/delete/confirm', {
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
