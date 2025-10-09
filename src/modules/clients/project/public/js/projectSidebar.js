// /project/js/projectSidebar.js

import { D } from '/project/js/projectDOM.js';
import { invalidateProjectsList, broadcastProjectsUpdated, savePinnedStateToServer, saveProjectEmojiToServer } from '/project/js/projectManager.js';

const LAST_PROJECT_KEY = 'mixnet_last_project';

// --- Emoji picker utils ---
const EMOJI_LIST = ['📁','📝','📦','🔥','✨','🚀','💡','🎯','📌','🔒','🔧','🎨','📚','💼','🤖','🧠','📈','☎️','🗂️','🧭','🛠️','🧩','📅'];
const EMOJI_LS_PREFIX = 'mixnet_project_emoji_';

function getSavedEmoji(projectId) {
    try { return localStorage.getItem(EMOJI_LS_PREFIX + projectId); } catch(e){ return null; }
}

function setSavedEmoji(projectId, emoji) {
    try {
        if (!projectId) return;
        localStorage.setItem(EMOJI_LS_PREFIX + projectId, emoji);
        try { window.dispatchEvent(new CustomEvent('project-emoji-changed', { detail: { projectId, emoji } })); } catch(e) {}
    } catch(e) {}
}


// --- Emoji picker: делегированная инициализация ---
export function initEmojiPicker(containerOrSelector = null) {
    const container = (typeof containerOrSelector === 'string')
        ? document.querySelector(containerOrSelector)
        : (containerOrSelector || document.querySelector('#chatsList'));
    if (!container) return null;

    let open = null;

    function createPickerDOM(currentEmoji) {
        const wrap = document.createElement('div');
        wrap.className = 'emoji-picker';
        EMOJI_LIST.forEach(e => {
            const b = document.createElement('button');
            b.type = 'button';
            b.textContent = e;
            b.setAttribute('aria-label', `Выбрать ${e}`);
            wrap.appendChild(b);
        });
        return wrap;
    }

    function closeOpenPicker() {
        if (!open) return;
        try { open.pickerEl.remove(); } catch(e) {}
        document.removeEventListener('click', onDocClick);
        document.removeEventListener('keydown', onDocKey);
        open = null;
    }

    function onDocClick(ev) {
        if (!open) return;
        if (open.anchor.contains(ev.target) || open.pickerEl.contains(ev.target)) return;
        closeOpenPicker();
    }

    function onDocKey(ev) {
        if (!open) return;
        if (ev.key === 'Escape') {
            ev.preventDefault();
            closeOpenPicker();
        }
    }

    // делегированный обработчик кликов внутри контейнера
    container.addEventListener('click', (ev) => {
        const btn = ev.target.closest('.chat-emoji');
        if (!btn) return;
        ev.stopPropagation();
        ev.preventDefault();

        const chatItem = btn.closest('.chat-item');
        if (!chatItem) return;
        const projectId = chatItem.dataset.projectId || '';

        // toggle
        if (open && open.anchor === btn) { closeOpenPicker(); return; }
        closeOpenPicker();

        const cur = getSavedEmoji(projectId) || btn.textContent;
        const picker = createPickerDOM(cur);

        // position: append to chatItem (chat-item already position:relative in CSS); если нет — ставим
        if (getComputedStyle(chatItem).position === 'static') chatItem.style.position = 'relative';
        chatItem.appendChild(picker);

        open = { pickerEl: picker, chatItem, anchor: btn, projectId };

        // обработка выбора emoji
        picker.addEventListener('click', async (pe) => {
            pe.stopPropagation();
            pe.preventDefault();
            const sel = pe.target.closest('button');
            if (!sel) return;

            // trim + limit length on client
            const emoji = (sel.textContent || '').trim().slice(0, 4);
            btn.textContent = emoji;
            setSavedEmoji(projectId, emoji);

            // try to persist on server (fire and forget, but log errors)
            if (projectId) {
                try {
                    await saveProjectEmojiToServer(projectId, emoji);
                    try { invalidateProjectsList(); } catch(e) {}
                    try { broadcastProjectsUpdated(); } catch(e) {}
                } catch (e) {
                    console.warn('save emoji failed', e);
                }
            }

            closeOpenPicker();
        });

        // закрываем при клике вне
        setTimeout(() => {
            document.addEventListener('click', onDocClick);
            document.addEventListener('keydown', onDocKey);
        }, 0);
    });

    return {
        renderAllFromStorage() {
        container.querySelectorAll('.chat-item').forEach(item => {
            const pid = item.dataset.projectId || '';
            const e = getSavedEmoji(pid);
            if (e) {
                const b = item.querySelector('.chat-emoji');
                if (b) b.textContent = e;
            }
        });
        },
        setEmojiOnItem(projectId, emoji) {
            if (!projectId) return;
            const el = container.querySelector(`.chat-item[data-project-id="${projectId}"]`);
            if (el) {
                const b = el.querySelector('.chat-emoji');
                if (b) b.textContent = emoji;
            }
            setSavedEmoji(projectId, emoji);
        }
    };
}

// ---------- module-level helpers for menu ----------
let _sidebarMenuGlobalWired = false;
function _closeAllMenus() {
    document.querySelectorAll('.menu-dropdown[aria-hidden="false"]').forEach(d => {
        d.setAttribute('aria-hidden', 'true');
        const btn = d.parentNode && d.parentNode.querySelector('.menu-btn');
        if (btn) btn.setAttribute('aria-expanded', 'false');
    });
}

// helper: синхронизировать внешний вид menuBtn с состоянием pinned
function _updateMenuBtnPinnedState(el, pinned) {
    try {
        const actions = el.querySelector('.project-actions');
        if (!actions) return;

        const btn = actions.querySelector('.menu-btn');
        const pinIcon = actions.querySelector('.pin-icon');

        if (pinned) {
            if (pinIcon) pinIcon.style.display = '';
            if (btn) {
                btn.title = 'Действия';
                btn.setAttribute('aria-pressed', 'true');
            }
            el.classList.add('pinned');
        } else {
            if (pinIcon) pinIcon.style.display = 'none';
            if (btn) {
                btn.title = 'Действия';
                btn.removeAttribute('aria-pressed');
            }
            el.classList.remove('pinned');
        }
    } catch (e) {
        console.warn('_updateMenuBtnPinnedState failed', e);
    }
}


// Инициализирует sidebar
export function initSidebarState(sidebarEl) {
    try {
        const collapsed = localStorage.getItem('mixnet_sidebar_collapsed') === '1';
        if (!sidebarEl) sidebarEl = document.querySelector('#sidebar');
        if (!sidebarEl) return;

        if (collapsed) {
            sidebarEl.classList.add('collapsed');
            document.documentElement.style.setProperty('--sidebar-w',
                (parseInt(getComputedStyle(document.documentElement).getPropertyValue('--sidebar-collapsed-w')) || 72) + 'px'
            );
        } else {
            sidebarEl.classList.remove('collapsed');
            document.documentElement.style.setProperty('--sidebar-w', '260px');
        }
    } catch (e) { 
        console.warn('initSidebarState failed', e); 
    }
}


// Получить элемент по project_id
export function getSidebarItem(projectId) {
    return document.querySelector(`.chat-item[data-project-id="${projectId}"]`);
}


// Выделение проекта
export function selectSidebarProject(projectId, { scrollIntoView = true, persist = true } = {}) {
    try {
        document.querySelectorAll('.chat-item.selected').forEach(el => el.classList.remove('selected'));
        if (!projectId) {
            try { if (persist) localStorage.removeItem(LAST_PROJECT_KEY); } catch(e) {}
            return;
        }
        const el = getSidebarItem(projectId);
        if (!el) {
            try { if (persist) localStorage.setItem(LAST_PROJECT_KEY, projectId); } catch(e) {}
            return;
        }
        el.classList.add('selected');

        try { if (persist) localStorage.setItem(LAST_PROJECT_KEY, projectId); } catch(e) {}
        if (scrollIntoView) el.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    } catch (e) {
        console.warn('selectSidebarProject failed', e);
    }
}


// Добавляет проект в sidebar
export function addSidebarProject({ projectId, projectTitle, subtitle = 'Только что', select = true, pinned = false, emoji = null }, chatsListEl=null, onOpen=null, onDelete=null) {
    const chatsList = chatsListEl || D.chatsList();
    if (!chatsList) return;
    if (!projectId) return;

    // Если уже есть - обновим и вернём
    const existing = chatsList.querySelector(`.chat-item[data-project-id="${projectId}"]`);
    if (existing) {
        const titleEl = existing.querySelector('.chat-title');
        const subEl = existing.querySelector('.chat-sub');
        if (titleEl && projectTitle) titleEl.textContent = projectTitle;
        if (subEl && subtitle) subEl.textContent = subtitle;
        existing.title = projectTitle || existing.title || 'Без названия';
        chatsList.prepend(existing);
        if (select) selectSidebarProject(projectId, { scrollIntoView: false, persist: false });
        if (pinned) {
            existing.classList.add('pinned');
            try { _updateMenuBtnPinnedState(existing, true); } catch(e) {}
        }
        return existing;
    }

    const el = document.createElement('div');
    el.className = 'chat-item';
    el.dataset.projectId = projectId;
    el.title = projectTitle || 'Без названия';

    // emoji badge
    const emojiBtn = document.createElement('button');
    emojiBtn.type = 'button';
    emojiBtn.className = 'chat-emoji';
    emojiBtn.setAttribute('aria-label', 'Иконка проекта — выбрать эмоджи');
    
    // сначала попробуем взять сохранённое, иначе случайная
    let saved = getSavedEmoji(projectId) || emoji || '📝';
    try { setSavedEmoji(projectId, saved); } catch(e) {}
    emojiBtn.textContent = saved;
    emojiBtn.title = 'Эмоджи проекта';

    const left = document.createElement('div');
    left.className = 'chat-left';
    left.tabIndex = 0;
    left.style.display = 'flex';
    left.style.flexDirection = 'column';
    left.style.minWidth = '0';

    const titleEl = document.createElement('div');
    titleEl.className = 'chat-title';
    titleEl.textContent = projectTitle || 'Без названия';
    titleEl.style.whiteSpace = 'nowrap';
    titleEl.style.overflow = 'hidden';
    titleEl.style.textOverflow = 'ellipsis';

    const subEl = document.createElement('div');
    subEl.className = 'chat-sub';
    subEl.textContent = subtitle;

    left.appendChild(titleEl);
    left.appendChild(subEl);

    // Меню три точки + dropdown + pin-icon
    const actions = document.createElement('div');
    actions.className = 'project-actions';

    let sanitized = String(projectId).replace(/[^\w-]/g, '');
    if (/^\d/.test(sanitized) || sanitized.length === 0) sanitized = 'id' + sanitized;
    const menuId = `menu-${sanitized}`;

    actions.innerHTML = `
        <span class="pin-icon" aria-hidden="true" style="display:none;">📌</span>
        <button id="menuBtn-${menuId}" class="menu-btn" type="button" aria-haspopup="true" aria-expanded="false" aria-controls="${menuId}" title="Действия">
            ⋯
        </button>
        <div id="${menuId}" class="menu-dropdown" role="menu" aria-hidden="true">
            <button class="menu-item" data-action="pin" role="menuitem">Закрепить</button>
            <button class="menu-item" data-action="rename" role="menuitem">Переименовать</button>
            <button class="menu-item" data-action="delete" role="menuitem" style="color:#ef476f; font-weight:700">Удалить</button>
        </div>
    `;

    el.appendChild(emojiBtn);
    el.appendChild(left);
    el.appendChild(actions);
    chatsList.prepend(el);

    // helper: синхронизировать UI состояния pin
    function _setPinnedState(el, pinned, opts = {}) {
        try {
            if (pinned) {
                el.classList.add('pinned');
            } else {
                el.classList.remove('pinned');
            }

            // pin icon
            const pinIcon = actions.querySelector('.pin-icon');
            if (pinIcon) {
                pinIcon.style.display = pinned ? '' : 'none';
                pinIcon.style.fontSize = '13px';
                pinIcon.title = pinned ? 'Проект закреплён' : '';
            }

            // menu item text
            const menuPinItem = actions.querySelector('.menu-item[data-action="pin"]');
            if (menuPinItem) menuPinItem.textContent = pinned ? 'Открепить' : 'Закрепить';

            // Синхронизируем menuBtn отображение (иконка/текст)
            try { _updateMenuBtnPinnedState(el, pinned); } catch(e) {}

            // если pinned и нужно — сохранять selection (по требованиям: НЕ выделять как выбранный)
            if (pinned && opts.persistSelection) {
                try { selectSidebarProject(projectId, { scrollIntoView: true, persist: true }); } catch(e) {}
            }
        } catch (e) {
            console.warn('_setPinnedState failed', e);
        }
    }

    // initial visual state (если элемент изначально должен быть помечен)
    _setPinnedState(el, Boolean(pinned), { persistSelection: false });

    // Клик "Открыть проект"
    el.addEventListener('click', (ev) => {
        if (ev.target.closest('.project-actions') || ev.target.closest('.chat-emoji')) return;
        ev.stopPropagation();
        selectSidebarProject(projectId, { persist: true });
        if (typeof onOpen === 'function') onOpen(projectId, titleEl.innerText);
    });

    // keyboard accessibility для левой колонки
    left.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            left.click();
        }
    });

    // --- меню: переключатель dropdown ---
    const menuBtn = actions.querySelector('.menu-btn');
    const dropdown = actions.querySelector('.menu-dropdown');

    menuBtn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        if (!_sidebarMenuGlobalWired) {
            _sidebarMenuGlobalWired = true;
            document.addEventListener('click', () => _closeAllMenus());
            document.addEventListener('keydown', (e) => { if (e.key === 'Escape') _closeAllMenus(); });
        }

        // перед открытием обновим текст пункта меню в зависимости от текущего состояния
        const isPinnedNow = el.classList.contains('pinned');
        const menuPinItem = dropdown.querySelector('.menu-item[data-action="pin"]');
        if (menuPinItem) menuPinItem.textContent = isPinnedNow ? 'Открепить' : 'Закрепить';

        const expanded = menuBtn.getAttribute('aria-expanded') === 'true';
        _closeAllMenus();
        if (!expanded) {
            dropdown.setAttribute('aria-hidden', 'false');
            menuBtn.setAttribute('aria-expanded', 'true');
            const firstItem = dropdown.querySelector('.menu-item');
            firstItem?.focus?.();
        }
    });
    
    // --- INLINE RENAME HANDLER ---
    async function doRename(newTitle) {
        const trimmed = (newTitle || '').trim();
        if (!trimmed) return false;

        try {
            const res = await fetch(`/project/rename/${encodeURIComponent(projectId)}`, {
                method: 'POST',
                credentials: 'same-origin',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ title: trimmed })
            });
            if (!res.ok) throw new Error('server rename failed ' + res.status);
        } catch (err) {
            console.warn('rename request failed (falling back to local):', err);
        }
        titleEl.innerText = trimmed;
        el.title = trimmed;
        try { invalidateProjectsList(); } catch(e) {}
        return true;
    }

    // обработка пунктов меню (делегированно для этого dropdown)
    dropdown.addEventListener('click', async (ev) => {
        ev.stopPropagation();
        const item = ev.target.closest('.menu-item');
        if (!item) return;

        const action = item.dataset.action;
        _closeAllMenus();

        if (action === 'pin') {
            const wasPinned = el.classList.contains('pinned');
            if (wasPinned) {
                _setPinnedState(el, false, { persistSelection: false });
                try { 
                    savePinnedStateToServer(projectId, false).catch(e => 
                        console.warn('savePinnedStateToServer failed', e)
                    ); 
                } catch(e){ 
                    console.warn(e);
                }
            } else {
                try { 
                    promoteSidebarProject(projectId, { projectTitle: titleEl.innerText || 'Проект', select: false });
                } catch (err) {
                    chatsList.prepend(el);
                }
                _setPinnedState(el, true, { persistSelection: false });
                try { 
                    savePinnedStateToServer(projectId, true).catch(e => 
                        console.warn('savePinnedStateToServer failed', e)
                    ); 
                } catch(e) { 
                    console.warn(e); 
                }
            }
        } else if (action === 'rename') {
            if (el._editing) return;
            el._editing = true;

            const cur = titleEl.innerText || '';
            const input = document.createElement('input');
            input.type = 'text';
            input.className = 'inline-rename-input';
            input.value = cur;
            input.setAttribute('aria-label', 'Новое имя проекта');
            input.style.width = '100%';
            input.style.boxSizing = 'border-box';
            input.style.fontWeight = '600';
            input.style.background = 'transparent';
            input.style.border = '1px solid rgba(255,255,255,0.06)';
            input.style.padding = '6px 8px';
            input.style.borderRadius = '6px';
            input.style.color = 'inherit';

            titleEl.style.display = 'none';
            left.insertBefore(input, subEl);
            requestAnimationFrame(() => { 
                input.focus(); 
                input.select(); 
            });

            // helper: завершение (apply or cancel)
            let finished = false;
            async function applyRename() {
                if (finished) return;
                finished = true;
                const val = input.value || '';
                if (val.trim() && val.trim() !== cur) await doRename(val);
                cleanup();
            }

            function cancelRename() {
                if (finished) return;
                finished = true;
                cleanup();
            }
            
            function cleanup() {
                try { input.remove(); } catch(e) {}
                titleEl.style.display = '';
                el._editing = false;
            }

            input.addEventListener('keydown', async (e) => {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    await applyRename();
                } else if (e.key === 'Escape') {
                    e.preventDefault();
                    cancelRename();
                }
            });

            input.addEventListener('blur', async () => {
                setTimeout(async () => { await applyRename(); }, 120);
            });
        } else if (action === 'delete') {
            if (!confirm(`Удалить проект "${titleEl.innerText || projectId}"?`)) return;
            try {
                if (typeof onDelete === 'function') {
                    await onDelete(projectId, el);
                } else {
                    el.remove();
                }
                try { localStorage.removeItem(EMOJI_LS_PREFIX + projectId); } catch(e) {}
                try { invalidateProjectsList(); } catch(e) {}
                try { broadcastProjectsUpdated(); } catch(e) {}
            } catch (err) {
                console.error('delete failed', err);
                showNotification('Не удалось удалить проект: ' + (err.message || err));
            }
        }
    });

    if (select) selectSidebarProject(projectId, { scrollIntoView: false, persist: false });

    return el;
}


// Новая утилита: продвинуть проект наверх (обновить текст/подзаголовок и опционально выделить)
export function promoteSidebarProject(projectId, { projectTitle = null, subtitle = 'Только что', select = true } = {}) {
    if (!projectId) return;
    
    const chatsList = D.chatsList();
    if (!chatsList) return;

    const el = getSidebarItem(projectId);
    if (el) {
        const titleEl = el.querySelector('.chat-title');
        const subEl = el.querySelector('.chat-sub');
        if (titleEl && projectTitle) titleEl.textContent = projectTitle;
        if (subEl && subtitle) subEl.textContent = subtitle;

        // Переместим наверх
        chatsList.prepend(el);
        if (select) selectSidebarProject(projectId, { scrollIntoView: true, persist: false });
        return el;
    }

    // Если нет элемента — добавим (можно передать onOpen/onDelete как null)
    return addSidebarProject({ projectId, projectTitle, subtitle, select }, chatsList, null, null);
}




// --- Sidebar footer menu logic ---
(function(){
    const settingsBtn = document.getElementById('settingsBtn');
    const footerMenu = document.getElementById('footerMenu');
    const deleteAllBtn = document.getElementById('deleteAllBtn');
    const sidebar = document.getElementById('sidebar');
    const chatsList = document.getElementById('chatsList');

    if (!settingsBtn || !footerMenu) return;

    function openMenu(open=true){
        footerMenu.setAttribute('aria-hidden', String(!open));
        settingsBtn.setAttribute('aria-expanded', String(open));
    }

    settingsBtn.addEventListener('click', (e)=>{
        const isOpen = footerMenu.getAttribute('aria-hidden') === 'false';
        openMenu(!isOpen);
        e.stopPropagation();
    });

    // close on outside click
    document.addEventListener('click', (e) => {
        if (!footerMenu.contains(e.target) && !settingsBtn.contains(e.target)){
            openMenu(false);
        }
    });

    // close on Esc
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') openMenu(false);
    });

    // DELETE ALL action: показываем подтверждение и посылаем запрос на бэкенд
    deleteAllBtn.addEventListener('click', async (e) => {
        e.stopPropagation();
        openMenu(false);

        // Подтверждение
        const ok = confirm('Вы уверены? Это удалит все проекты навсегда.');
        if (!ok) return;
        const answer = prompt('Введите DELETE чтобы подтвердить удаление:');
        if (answer !== 'DELETE') return;

        try {
            const res = await fetch('/project/delete-all', { 
                method: 'DELETE', 
                credentials: 'same-origin',
                headers: {'Content-Type':'application/json'} 
            });
            if (!res.ok) throw new Error('Server returned ' + res.status);
            if (chatsList) chatsList.innerHTML = '';
            showNotification('Все проекты удалены');
        } catch (err) {
            console.error('delete all failed', err);
            showNotification('Не удалось удалить проекты: ' + (err.message || err));
        }
    });
})();
