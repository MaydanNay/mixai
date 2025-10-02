// src/modules/clients/business_platform/public/js/agent/toggleAgent.js

(function(){
    'use strict';
    document.addEventListener('DOMContentLoaded', () => {
        const input = document.getElementById('agent-toggle');
        if (!input) return;
        if (input.dataset.toggleInitialized === '1') return;
        input.dataset.toggleInitialized = '1';

        const agentId = input.dataset.agentId;
        const statusEl = document.querySelector('.agent-status'); 

        async function toggleServer() {
            if (!agentId) return Promise.reject(new Error('no agent id'));
            return fetch(`/business/agent/${agentId}/toggle_active`, {
                method: 'POST',
                credentials: 'same-origin',
                headers: { 'Accept': 'application/json', 'X-Requested-With': 'XMLHttpRequest' }
            }).then(async r => {
                if (!r.ok) throw new Error('network');
                return r.json();
            });
        }

        input.addEventListener('change', async (e) => {
            const prevChecked = input.checked;
            input.disabled = true;

            try {
                const resp = await toggleServer();
                if (!resp || !resp.ok) throw new Error(resp && resp.error ? resp.error : 'server error');

                const active = !!resp.agent_active;
                input.checked = active;

                if (statusEl) {
                    statusEl.classList.toggle('active', active);
                    statusEl.classList.toggle('inactive', !active);
                }

                if (typeof showNotification === 'function') {
                    showNotification(`Агент ${active ? 'включён' : 'отключён'}`);
                }
            } catch(err) {
                console.error('toggle agent failed', err);
                input.checked = !prevChecked;
                if (typeof showNotification === 'function') {
                    showNotification('Не удалось переключить агента');
                }
            } finally {
                input.disabled = false;
            }
        });
    });
})();
