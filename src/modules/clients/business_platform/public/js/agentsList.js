document.addEventListener('DOMContentLoaded', () => {
    // клик по карточке - открываем страницу агента
    document.querySelectorAll('.agent-item').forEach(item => {
        item.addEventListener('click', (e) => {
            // если клик был по кнопке переключения - не навигируем
            if (e.target.closest('.toggle-active-btn')) return;
            const id = item.dataset.agentId;
            if (!id) return;
            window.location.href = `/business/agent/${id}`;
        });
    });

    // кнопка переключения активности
    document.querySelectorAll('.toggle-active-btn').forEach(btn => {
        btn.addEventListener('click', async (e) => {
            e.stopPropagation();
            const id = btn.dataset.agentId;
            if (!id) return;
            btn.disabled = true;
            try {
                const resp = await fetch(`/business/agent/${id}/toggle_active`, {
                    method: 'POST',
                    headers: { 'Accept': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
                });
                if (!resp.ok) throw new Error('Network error');
                const data = await resp.json();

                // обновим UI: статус
                const item = document.querySelector(`.agent-item[data-agent-id="${id}"]`);
                if (item) {
                    const statusEl = item.querySelector('.agent-status');
                    if (statusEl) {
                        if (data.agent_active) {
                            statusEl.classList.remove('inactive'); statusEl.classList.add('active');
                            statusEl.textContent = 'Активен';
                        } else {
                            statusEl.classList.remove('active'); statusEl.classList.add('inactive');
                            statusEl.textContent = 'Неактивен';
                        }
                    }
                }
            } catch (err) {
                console.error('Toggle error', err);
                showNotification('Не удалось переключить состояние агента');
            } finally {
                btn.disabled = false;
            }
        });
    });
});
