(function(){
    'use strict';
    const U = window.AgentUtils;
    if (!U) return;
    const SNAPSHOT_KEY_USED = (typeof SNAPSHOT_KEY !== 'undefined') ? SNAPSHOT_KEY : ('agent_snapshots_' + (typeof AGENT_ID !== 'undefined' ? AGENT_ID : ''));

    function loadSnapshots(){ try { return JSON.parse(localStorage.getItem(SNAPSHOT_KEY_USED) || '[]'); } catch(e){ return []; } }

    function compareObjects(a, b, basePath = '') {
        const diffs = [];
        const ta = (a === null ? 'null' : typeof a);
        const tb = (b === null ? 'null' : typeof b);
        if (ta !== 'object' || tb !== 'object' || a === null || b === null) {
            if (JSON.stringify(a) !== JSON.stringify(b)) diffs.push({ path: basePath || '(root)', a: a, b: b });
            return diffs;
        }
        const isArrA = Array.isArray(a);
        const isArrB = Array.isArray(b);
        if (isArrA || isArrB) {
            if (!isArrA || !isArrB) { diffs.push({ path: basePath || '(root)', a: a, b: b }); return diffs; }
            const maxLen = Math.max(a.length, b.length);
            for (let i = 0; i < maxLen; i++) { const p = basePath ? `${basePath}[${i}]` : `[${i}]`; diffs.push(...compareObjects(a[i], b[i], p)); }
            return diffs;
        }
        const keys = Array.from(new Set([...Object.keys(a||{}), ...Object.keys(b||{})]));
        keys.forEach(k => {
            const p = basePath ? `${basePath}.${k}` : k;
            if (!(k in a)) diffs.push({ path: p, a: undefined, b: b[k] });
            else if (!(k in b)) diffs.push({ path: p, a: a[k], b: undefined });
            else diffs.push(...compareObjects(a[k], b[k], p));
        });
        return diffs;
    }

    function pretty(v){ try { return (typeof v === 'object' ? JSON.stringify(v, null, 2) : String(v)); } catch(e){ return String(v); } }
    function escapeHtml(s){ return String(s).replace(/[&<>"]/g, function(m){ return ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'})[m]; }); }

    function renderDiffs(diffs){
        const container = U.q('diff-result');
        if (!container) return;
        if (!diffs || diffs.length === 0) { container.innerHTML = '<div style="font-weight:800;">Отличий не найдено</div>'; return; }
        const table = document.createElement('table'); table.style.width = '100%'; table.style.borderCollapse = 'collapse';
        table.innerHTML = '<thead><tr><th style="text-align:left;padding:6px;border-bottom:1px solid rgba(255,255,255,0.04);">Путь</th><th style="text-align:left;padding:6px;border-bottom:1px solid rgba(255,255,255,0.04);">Версия A</th><th style="text-align:left;padding:6px;border-bottom:1px solid rgba(255,255,255,0.04);">Версия B</th></tr></thead>';
        const tbody = document.createElement('tbody');
        diffs.forEach(d => {
            const tr = document.createElement('tr'); tr.style.verticalAlign = 'top';
            tr.innerHTML = `<td style="padding:8px;border-bottom:1px solid rgba(255,255,255,0.02);font-weight:700">${d.path}</td>
                            <td style="padding:8px;border-bottom:1px solid rgba(255,255,255,0.02);white-space:pre-wrap;font-family:monospace">${escapeHtml(pretty(d.a))}</td>
                            <td style="padding:8px;border-bottom:1px solid rgba(255,255,255,0.02);white-space:pre-wrap;font-family:monospace">${escapeHtml(pretty(d.b))}</td>`;
            tbody.appendChild(tr);
        });
        table.appendChild(tbody);
        container.innerHTML = ''; container.appendChild(table);
    }

    function populateDiffSelects(){
        const a = U.q('diff-a'), b = U.q('diff-b');
        if (!a || !b) return;
        const snaps = loadSnapshots();
        function fill(sel){
            sel.innerHTML = '';
            const optCur = document.createElement('option'); optCur.value = '__current__'; optCur.textContent = 'Текущая версия'; sel.appendChild(optCur);
            snaps.forEach((s, idx) => { const o = document.createElement('option'); o.value = String(idx); o.textContent = `${s.ts}${s.name ? ' - ' + s.name : ''}`; sel.appendChild(o); });
        }
        fill(a); fill(b);
        if (snaps.length >= 2) { a.value = '0'; b.value = '1'; }
        else if (snaps.length === 1) { a.value = '0'; b.value = '__current__'; }
        else { a.value = '__current__'; b.value = '__current__'; }
    }

    function getCurrentAgentState(){
        // minimal current state (we don't have access to server state here)
        const channels = Array.from(document.querySelectorAll('#channels-display .channel-badge')).map(b => b.dataset.channel);
        return { id: (typeof AGENT_ID !== 'undefined' ? AGENT_ID : null), name: (typeof AGENT_NAME !== 'undefined' ? AGENT_NAME : null), style: (document.getElementById('bot_style') && document.getElementById('bot_style').value) || null, role: "{{ agent.agent_role_key }}", channels: channels, ts: (new Date()).toISOString() };
    }

    function doDiff(){
        const aSel = U.q('diff-a'), bSel = U.q('diff-b');
        if (!aSel || !bSel) return;
        const snaps = loadSnapshots();
        function getByValue(v){
            if (v === '__current__' || v === '') return getCurrentAgentState();
            const idx = Number(v);
            return (snaps[idx] || null);
        }
        const A = getByValue(aSel.value);
        const B = getByValue(bSel.value);
        if (!A || !B) { if (U.q('diff-result')) U.q('diff-result').innerHTML = '<div class="no-channels">Выберите валидные версии для сравнения</div>'; return; }
        const diffs = compareObjects(A, B);
        renderDiffs(diffs);
    }

    document.addEventListener('DOMContentLoaded', function(){
        // open modal handler
        document.addEventListener('click', function(ev){
            const btn = ev.target.closest && ev.target.closest('#compare-versions-btn');
            if (btn) { ev.preventDefault(); const modal = U.q('diff-modal'); if (modal) { populateDiffSelects(); modal.style.display = 'flex'; } }
        });
        const doBtn = U.q('do-diff'); if (doBtn) doBtn.addEventListener('click', function(e){ e.preventDefault(); doDiff(); });
        const closeBtn = U.q('diff-close'); if (closeBtn) closeBtn.addEventListener('click', function(){ const m = U.q('diff-modal'); if (m) m.style.display = 'none'; });
        // prepopulate
        try { populateDiffSelects(); } catch(e) {}
    });
})();
