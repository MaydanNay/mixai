document.addEventListener('DOMContentLoaded', () => {
    const btnOpen = document.getElementById('delete-request-btn');
    const modal = document.getElementById('delete-modal');
    const headerEl = document.getElementById('delete-modal-header');
    const messageEl = document.getElementById('delete-modal-message');
    const errorP = document.getElementById('delete-error');
    const codeSection = document.getElementById('code-section');
    const btnConfirm = document.getElementById('confirm-delete-btn');
    const input = document.getElementById('delete-code-input');

    // Открываем модалку и показываем секцию ввода кода
    btnOpen.addEventListener('click', async () => {
        if (!confirm('Вы уверены, что хотите удалить аккаунт? Это будет необратимо.')) {
            return;
        }

        // // Скрываем всё перед запросом
        // headerEl.style.display = 'none';
        // messageEl.style.display = 'none';
        // codeSection.style.display = 'none';
        // errorP.style.display = 'none';
        // btnConfirm.disabled = true;
        // input.value = '';
        LoadingOverlay.show(modal);

        try {
            // Отправляем запрос на отправку кода
            const res = await fetch('/account/delete/request', {
                method: 'POST',
                credentials: 'same-origin'
            });
            const payload = await res.json();

            modal.classList.add('show');
            if (res.ok) {
                headerEl.style.display = 'block';
                messageEl.style.display = 'block';
                codeSection.style.display = 'block';
                errorP.style.display = 'none';
                headerEl.textContent = payload.masked_message;
            } else {
                headerEl.style.display = 'none';
                messageEl.style.display = 'none';
                codeSection.style.display = 'none';
                errorP.textContent = payload.detail || 'Не удалось отправить код.';
                errorP.style.display = 'block';
            }
        } catch (err) {
            showNotification('Ошибка сети, попробуйте позже');
            throw err;
        } finally {
            LoadingOverlay.hide(modal);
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
