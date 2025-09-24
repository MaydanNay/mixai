// /business/js/agent/full-chat.js
(function(){
    'use strict';
    const U = window.AgentUtils;
    if (!U) return;
    const MSG_KEY = ('agent_messages_' + (typeof AGENT_ID !== 'undefined' ? AGENT_ID : ''));

    function loadMessages(){
        try { const raw = localStorage.getItem(MSG_KEY); return raw ? JSON.parse(raw) : []; } catch(e){ return []; }
    }
    function saveMessages(arr){ try { localStorage.setItem(MSG_KEY, JSON.stringify(arr)); } catch(e) {} }

    function renderFullChat(){
        const log = U.q('full-chat-log');
        if (!log) return;
        const filter = U.q('chat-filter');
        const val = filter ? filter.value : 'all';
        const msgs = loadMessages().sort((a,b)=> new Date(a.created_at) - new Date(b.created_at));
        const shown = val === 'all' ? msgs : msgs.filter(m=> m.user_id === val);
        log.innerHTML = '';
        if (!shown.length){
            const empty = document.createElement('div');
            empty.className = 'no-channels'; empty.style.padding = '12px'; empty.style.fontWeight = '700';
            empty.textContent = 'Нет сообщений для выбранного пользователя'; log.appendChild(empty); return;
        }
        shown.forEach(m=>{
            const div = document.createElement('div'); div.className = 'chat-message';
            div.innerHTML = `<span class="who" style="color:${m.role==='user'? '#7fe8f4':'#fefefe'}">${m.role==='user'? (m.user_name || m.user_id) : 'Агент'}</span>
                             <span class="when" style="color:var(--muted);font-size:12px">${U.timeAgoISO(m.created_at)}</span>
                             <div style="margin-top:6px;color:var(--subtext);font-weight:600">${m.text}</div>`;
            log.appendChild(div);
        });
        log.scrollTop = log.scrollHeight;
    }

    function openCloseHandlers(){
        const closeBtn = U.q('full-chat-close');
        if (closeBtn) closeBtn.addEventListener('click', ()=> { const m = U.q('full-chat-modal'); if (m) m.style.display = 'none'; });

        const sendBtn = U.q('chat-send');
        if (sendBtn){
            sendBtn.addEventListener('click', ()=>{
                const input = U.q('chat-input');
                const text = (input && input.value || '').trim();
                if (!text) return;
                const filter = U.q('chat-filter');
                const userId = (filter && filter.value && filter.value !== 'all') ? filter.value : 'tester';
                const msg = {
                    id: 'm' + Date.now(),
                    user_id: userId,
                    user_name: userId === 'tester' ? 'Tester' : (loadMessages().find(x=>x.user_id===userId) || {}).user_name || userId,
                    role: 'user',
                    text: text,
                    created_at: new Date().toISOString()
                };
                const arr = loadMessages();
                arr.unshift(msg);
                saveMessages(arr);
                if (input) input.value = '';
                renderFullChat();
                if (window.AgentMessages && typeof window.AgentMessages.render === 'function') window.AgentMessages.render();
            });
        }

        const filterEl = U.q('chat-filter');
        if (filterEl) filterEl.addEventListener('change', ()=> { renderFullChat(); const meta = U.q('chat-meta'); if (meta) meta.textContent = `Показывает: ${filterEl.options[filterEl.selectedIndex].text}`; });
    }

    // expose renderFullChat for other modules
    window.renderFullChat = renderFullChat;

    document.addEventListener('DOMContentLoaded', function(){
        openCloseHandlers();
    });
})();
