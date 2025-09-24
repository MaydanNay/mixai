document.addEventListener('DOMContentLoaded', () => {
    const modal = document.getElementById('business-modal');
    const modalContent = modal ? modal.querySelector('.modal-content') : null;
    const closeButtons = modal ? modal.querySelectorAll('.modal-close') : [];
    const openBtn = modal ? modal.querySelector('#biz-open') : null;

    let lastOpener = null;
    function showModal(opener) {
        if (!modal) return;
        lastOpener = opener || document.activeElement;
        modal.classList.add('show');
        modal.setAttribute('aria-hidden','false');
        const focusable = modal.querySelector('button, [href], input, select, textarea');
        if (focusable) focusable.focus();
        document.addEventListener('keydown', onKey);
    }
    function hideModal() {
        if (!modal) return;
        modal.classList.remove('show');
        modal.setAttribute('aria-hidden','true');
        document.removeEventListener('keydown', onKey);
        try { if (lastOpener && typeof lastOpener.focus === 'function') lastOpener.focus(); } catch(e){/*ignore*/}
        lastOpener = null;
    }
    function onKey(e) {
        if (e.key === 'Escape') hideModal();
    }

    // close handlers
    closeButtons.forEach(b => b.addEventListener('click', hideModal));
    if (modal) modal.addEventListener('click', (e) => { if (e.target === modal) hideModal(); });

    // делегируем клики по элементам списка
    document.querySelectorAll('.chat-item[data-business-id]').forEach(item => {
        item.addEventListener('click', async (e) => {
        if (e.target.closest('button') || e.target.closest('a') || e.target.closest('form')) return;

        const businessId = item.dataset.businessId;
        if (!businessId) return;

        try {
            const res = await fetch(`/manager/businesses/${encodeURIComponent(businessId)}/json`);
            if (!res.ok) throw new Error('not found');
            const data = await res.json();

            // заполнить поля модалки
            document.getElementById('biz-name').textContent = data.business_name || '';
            document.getElementById('biz-niche').textContent = data.business_niche || '';
            document.getElementById('biz-owner').textContent = data.business_owner_name || '';
            document.getElementById('biz-phone').textContent = data.business_phone || '';
            document.getElementById('biz-email').textContent = data.business_email || '';
            document.getElementById('biz-city').textContent = data.business_city || '';
            document.getElementById('biz-tariff').textContent = data.business_tariff || '';
            const cover = document.getElementById('biz-cover');
            if (cover) {
                if (data.business_cover) {
                    cover.style.backgroundImage = `url('${data.business_cover}')`;
                } else {
                    cover.style.backgroundImage = data.business_avatar ? `url('${data.business_avatar}')` : "none";
                }
            }

            // кнопка "Открыть" — ведёт на страницу бизнеса (или на нужный URL)
            if (openBtn) {
                openBtn.onclick = (ev) => {
                    ev.stopPropagation();
                    window.location.href = `/business/login`;
                };
            }
            showModal(item);
        } catch (err) {
            console.error('Failed to load business', err);
            showNotification('Не удалось загрузить данные бизнеса');
        }
        });
    });
});
