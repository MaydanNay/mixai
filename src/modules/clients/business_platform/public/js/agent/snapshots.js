(function(){
    'use strict';
    const U = window.AgentUtils;
    if (!U) return;
    const SNAPSHOT_KEY_USED = (typeof SNAPSHOT_KEY !== 'undefined') ? SNAPSHOT_KEY : ('agent_snapshots_' + (typeof AGENT_ID !== 'undefined' ? AGENT_ID : ''));

    function loadSnapshots(){ try { return JSON.parse(localStorage.getItem(SNAPSHOT_KEY_USED) || '[]'); } catch(e){ return []; } }
    function saveSnapshots(arr){ try { localStorage.setItem(SNAPSHOT_KEY_USED, JSON.stringify(arr || [])); } catch(e){} }

    function currentAgentState(){
        const channels = Array.from(document.querySelectorAll('#channels-display .channel-badge')).map(b => b.dataset.channel);
        return { id: AGENT_ID || null, name: AGENT_NAME || null, style: (document.getElementById('bot_style') && document.getElementById('bot_style').value) || null, role: "{{ agent.agent_role_key }}", channels: channels, ts: (new Date()).toISOString() };
    }

    function renderSnapshotList(){
        const select = U.q('versions-select');
        const countEl = U.q('snapshots-count');
        if (!select) return;
        const arr = loadSnapshots();
        select.innerHTML = '<option value="">Текущая версия</option>';
        arr.forEach((s, idx) => {
            const o = document.createElement('option'); o.value = idx; const name = s.name ? ` - ${s.name}` : ''; o.textContent = `${s.ts}${name}`; select.appendChild(o);
        });
        if (countEl) countEl.textContent = arr.length ? `${arr.length} snapshot(ов)` : 'Нет snapshot';
    }

    document.addEventListener('DOMContentLoaded', function(){
        renderSnapshotList();
        const saveBtn = U.q('save-snapshot-btn');
        if (saveBtn){
            saveBtn.addEventListener('click', function(e){
                e.preventDefault();
                try {
                    const arr = loadSnapshots();
                    const state = currentAgentState();
                    const name = prompt('Имя snapshot:', '');
                    if (name && name.trim()) state.name = name.trim();
                    arr.unshift(state);
                    if (arr.length > 20) arr.length = 20;
                    saveSnapshots(arr);
                    renderSnapshotList();
                    U.showNotification('Snapshot сохранён локально');
                } catch (err) { console.error('save snapshot failed', err); U.showNotification('Ошибка при сохранении snapshot'); }
            });
        }

        const exportBtn = U.q('export-agent-btn');
        if (exportBtn){
            exportBtn.addEventListener('click', (e)=>{
                e.preventDefault();
                const payload = { meta: { exported_at: (new Date()).toISOString(), source: 'mixlink-frontend' }, agent: { id: AGENT_ID, name: AGENT_NAME }, snapshots: loadSnapshots() };
                const dataStr = JSON.stringify(payload, null, 2);
                const blob = new Blob([dataStr], { type: 'application/json' });
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a'); a.href = url; a.download = `${AGENT_NAME || 'agent'}-${AGENT_ID}.json`; document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
                U.showNotification('Экспортирован JSON агента');
            });
        }

        const importInput = U.q('import-file-input');
        if (importInput){
            importInput.addEventListener('change', async (e) => {
                const f = e.target.files && e.target.files[0];
                if (!f) return;
                try {
                    const txt = await f.text();
                    const json = JSON.parse(txt);
                    const snaps = loadSnapshots();
                    snaps.unshift({ ts: (new Date()).toISOString(), name: json.agent.name || 'imported', imported: true, ...json.agent });
                    localStorage.setItem(SNAPSHOT_KEY_USED, JSON.stringify(snaps.slice(0,20)));
                    U.showNotification('Импорт завершён - snapshot добавлен локально');
                    const saveBtnLocal = U.q('save-snapshot-btn'); if (saveBtnLocal) saveBtnLocal.click();
                } catch (err) {
                    console.error(err);
                    U.showNotification('Ошибка импорта: неверный JSON');
                } finally { importInput.value = ''; }
            });
        }
    });
})();
