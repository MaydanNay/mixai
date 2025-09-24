(function(){
    'use strict';
    const U = window.AgentUtils;
    if (!U) return;

    document.addEventListener('DOMContentLoaded', function() {
        const btn = U.q('toggle-agent-btn');
        const statusEl = U.q('agent-status');
        if (!btn) return;
        
        if (btn.dataset.toggleInitialized === '1') return;
        btn.dataset.toggleInitialized = '1';
        const agentName = btn ? btn.dataset.agentName : 'агент';
        async function doToggle(e){
            e?.preventDefault?.();
            if (btn.disabled) return;
            btn.disabled = true;
            const active = btn.classList.contains('enable');
            const willBeActive = active;
            if (statusEl) {
                statusEl.classList.toggle('active', willBeActive);
                statusEl.classList.toggle('inactive', !willBeActive);
                statusEl.textContent = willBeActive ? 'Активен' : 'Неактивен';
            }
            btn.classList.toggle('disable', willBeActive);
            btn.classList.toggle('enable', !willBeActive);
            const textSpan = btn.querySelector('.btn-text');
            if (textSpan) textSpan.textContent = willBeActive ? 'Отключить AI-агента' : 'Включить AI-агента';
            showNotification(`Агент «${agentName}» ${willBeActive ? 'включён' : 'отключён'} (локально)`);
            setTimeout(()=> btn.disabled = false, 400);
        }
        btn.addEventListener('click', doToggle);
    });
})();
