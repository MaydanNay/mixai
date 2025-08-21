(function(){
    'use strict';
    const U = window.AgentUtils;
    if (!U) return;
    if (window._agentChannelsInit) return;
    window._agentChannelsInit = true;

    const agentId = (typeof AGENT_ID !== 'undefined' && AGENT_ID) ? AGENT_ID : '';
    const ALLOWED = ['waba','whatsapp','instagram','telegram'];
    const editBtn = U.q('edit-channels-btn'),
          editor = U.q('channels-editor'),
          wrapper = U.q('channels-wrapper'),
          tmpl = U.q('channel-select-template'),
          addBtn = U.q('add-channel-btn'),
          saveBtn = U.q('save-channels-btn'),
          cancelBtn = U.q('cancel-channels-btn'),
          display = U.q('channels-display');

    if (!editBtn || !editor || !wrapper || !tmpl || !saveBtn || !cancelBtn || !display) return;

    function createRow(value){
        const node = tmpl.content.cloneNode(true);
        const row = node.querySelector('.channel-row');
        const sel = row.querySelector('select.agent-channel-select');
        if (value) sel.value = value;
        const rem = row.querySelector('.remove-channel-btn');
        rem.addEventListener('click', (e)=> { e.preventDefault(); row.remove(); });
        wrapper.appendChild(row);
        return row;
    }

    function openEditor(){
        wrapper.innerHTML = '';
        const badges = Array.from(display.querySelectorAll('.channel-badge'));
        if (badges.length > 0) badges.forEach(b => createRow(b.dataset.channel));
        else createRow();
        editor.style.display = 'block'; editBtn.disabled = true;
    }
    function closeEditor(){ editor.style.display = 'none'; editBtn.disabled = false; }

    editBtn.addEventListener('click', (e)=>{ e.preventDefault(); openEditor(); });
    addBtn.addEventListener('click', (e)=>{ e.preventDefault(); createRow(); });
    cancelBtn.addEventListener('click', (e)=>{ e.preventDefault(); closeEditor(); });

    saveBtn.addEventListener('click', async (e)=>{
        e.preventDefault(); saveBtn.disabled = true;
        const selects = Array.from(wrapper.querySelectorAll('select.agent-channel-select'));
        let vals = selects.map(s => (s.value || '').toLowerCase()).filter(Boolean);
        const seen = new Set(); vals = vals.filter(v => { if (seen.has(v)) return false; seen.add(v); return true; });
        for (const v of vals){
            if (!ALLOWED.includes(v)){ U.showNotification('Недопустимый канал: ' + v); saveBtn.disabled = false; return; }
        }

        try {
            const resp = await fetch('/business/agent/' + encodeURIComponent(agentId) + '/channels', {
                method: 'POST',
                credentials: 'same-origin',
                headers: {'Content-Type': 'application/json','X-Requested-With': 'XMLHttpRequest','Accept': 'application/json'},
                body: JSON.stringify({ channels: vals })
            });
            let data = null;
            try { data = await resp.json(); } catch(e){ data = null; }
            if (!resp.ok){ console.error('save channels failed', resp.status, data); U.showNotification('Ошибка сервера при сохранении каналов'); return; }
            if (data && data.ok){
                const mapLabel = { 'waba': 'WABA', 'whatsapp': 'WhatsApp', 'instagram': 'Instagram', 'telegram': 'Telegram' };
                const container = document.createElement('div'); container.className = 'channels-list'; container.style.display = 'flex'; container.style.gap = '8px'; container.style.flexWrap = 'wrap';
                (data.agent_channels || []).forEach(ch=>{ const span = document.createElement('span'); span.className = 'channel-badge'; span.dataset.channel = ch; span.tabIndex = 0; span.textContent = mapLabel[ch] || ch; container.appendChild(span); });
                display.innerHTML = '';
                display.appendChild(container);
                try { localStorage.setItem('agent_channels_update', JSON.stringify({ agent_id: agentId, channels: data.agent_channels || [], ts: Date.now() })); } catch(e){}
                closeEditor(); U.showNotification('Каналы обновлены');
            } else { console.error('save channels: unexpected response', data); U.showNotification('Не удалось сохранить каналы (ответ сервера)'); }
        } catch (err){ console.error('save channels network error', err); U.showNotification('Ошибка сети при сохранении каналов'); } finally { saveBtn.disabled = false; }
    });
})();
