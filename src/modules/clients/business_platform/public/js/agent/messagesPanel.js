(function(){
    'use strict';
    const U = window.AgentUtils;
    if (!U) return;
    const MSG_KEY = (typeof SNAPSHOT_KEY !== 'undefined') ? SNAPSHOT_KEY.replace('snapshots','messages') : ('agent_messages_' + (typeof AGENT_ID !== 'undefined' ? AGENT_ID : ''));

    function loadMessages(){
        try { const raw = localStorage.getItem(MSG_KEY); return raw ? JSON.parse(raw) : []; } catch(e){ return []; }
    }
    function saveMessages(arr){ try { localStorage.setItem(MSG_KEY, JSON.stringify(arr)); } catch(e) {} }

    function renderMessagesList(){
        const listEl = U.q('messages-list');
        if (!listEl) return;
        const msgs = loadMessages().sort((a,b)=> new Date(b.created_at) - new Date(a.created_at));
        const recent = msgs.slice(0,10);
        listEl.innerHTML = '';

        const openAllBtn = U.q('open-all-chat');
        if (!recent.length){
            const empty = document.createElement('div');
            empty.className = 'no-channels';
            empty.style.padding = '12px';
            empty.style.fontWeight = '700';
            empty.textContent = 'К агенту не было обращений';
            listEl.appendChild(empty);
            if (openAllBtn) openAllBtn.disabled = true;
            const filter = U.q('chat-filter');
            if (filter) filter.innerHTML = '<option value="all">Все пользователи</option>';
            return;
        }
        if (openAllBtn) openAllBtn.disabled = false;

        recent.forEach(m=>{
            const item = document.createElement('div'); item.className = 'msg-item';
            const initials = (m.user_name || m.user_id || 'U').split(' ').map(s=>s[0]).slice(0,2).join('').toUpperCase();
            const avatar = document.createElement('div'); avatar.className='msg-avatar'; avatar.textContent = initials;
            const body = document.createElement('div'); body.className='msg-body';
            const meta = document.createElement('div'); meta.className='msg-meta';
            meta.innerHTML = `<span style="font-weight: 800; color: #fff">${m.user_name||m.user_id}</span> 
                <span>${U.timeAgoISO(m.created_at)}</span> 
                <span style="margin-left: auto; color: var(--muted); font-weight: 700">${m.role==='user' ? 'Пользователь' : 'Агент'}</span>`;
            const text = document.createElement('div'); text.className='msg-text'; text.textContent = m.text;
            body.appendChild(meta); body.appendChild(text);
            item.appendChild(avatar); item.appendChild(body);
            item.addEventListener('click', ()=> { openFullChat(m.user_id); });
            listEl.appendChild(item);
        });

        // fill chat-filter
        const filter = U.q('chat-filter');
        if (filter){
            const users = Array.from(new Set(loadMessages().map(m=> m.user_id + '|' + (m.user_name || m.user_id))));
            filter.innerHTML = '<option value="all">Все пользователи</option>';
            users.forEach(u=>{
                const [id,name] = u.split('|');
                const opt = document.createElement('option'); opt.value = id; opt.textContent = name;
                filter.appendChild(opt);
            });
        }
    }

    // expose openFullChat expected by messages-panel (if full-chat.js loaded later, it will override)
    window.openFullChat = window.openFullChat || function(userId){
        const modal = U.q('full-chat-modal');
        if (!modal) { location.href = '/business/chats' + (userId ? ('?user_id=' + encodeURIComponent(userId)) : ''); return; }
        modal.style.display = 'flex';
        const filter = U.q('chat-filter');
        if (filter) filter.value = userId || 'all';
        // render will be handled by full-chat.js
        if (typeof window.renderFullChat === 'function') window.renderFullChat();
        const meta = U.q('chat-meta'); if (meta && filter) meta.textContent = `Показывает: ${filter.options[filter.selectedIndex].text}`;
    };

    document.addEventListener('DOMContentLoaded', renderMessagesList);
    // also expose for manual re-render
    window.AgentMessages = { render: renderMessagesList, load: loadMessages, save: saveMessages };
})();
