// /project/js/projectModal.js

import { D } from '/project/js/projectDOM.js';
import { applyToolsState } from '/project/js/projectTools.js';
import { getProjectTools } from '/project/js/projectManager.js';
import { setLastProjectId, setLastThreadId } from '/project/js/projectWS.js';
import { loadProjectToolsIntoModal } from '/project/js/projectTools.js';
import { scrollChatToBottom, getSidebarComputedWidth, safeCloseSocket } from '/project/js/projectUtils.js';

export function resetModalTools() {
    try {
        applyToolsState([], null, null);
    } catch(e) { 
        console.warn('applyToolsState([]) failed', e); 
    }
    try {
        const chatModal = D.chatModal();
        const container = chatModal?.querySelector('.modal-selected-tools');
        if (container) container.remove();
    } catch(e) { 
        console.warn('clear modal-selected-tools failed', e); 
    }
    try { localStorage.removeItem('mixnet_selected_tools'); } catch(e) {}
}

export function getSidebarWidth(sidebarEl = null) {
    try {
        const sidebar = sidebarEl || D.sidebar();
        if (!sidebar) return parseInt(getComputedStyle(document.documentElement).getPropertyValue('--sidebar-collapsed-w')) || 72;
        if (sidebar.classList.contains('collapsed')) {
            return parseInt(getComputedStyle(document.documentElement).getPropertyValue('--sidebar-collapsed-w')) || 72;
        }
        return getSidebarComputedWidth();
    } catch(e) { 
        return 72; 
    }
}


export function updateBackdropAndPanel() {
    const sb = getSidebarWidth();
    document.documentElement.style.setProperty('--sidebar-w', sb + 'px');
    const chatModal = D.chatModal();
    const backdropEl = chatModal?.querySelector('.backdrop');
    const panelEl = chatModal?.querySelector('.panel');
    if (backdropEl) backdropEl.style.left = sb + 'px';
    if (panelEl) panelEl.style.left = sb + 'px';
}


export function closeAllModals({ exceptIds = [] } = {}) {
    try {
        if (!exceptIds.includes('chatModal') && typeof window.closeChatModal === 'function') {
            window.closeChatModal();
        }
    } catch (e) {}

    document.querySelectorAll('.tools-modal, .modal').forEach(el => {
        if (exceptIds.includes(el.id)) return;
        el.classList.remove('open','visible','show');
        try { el.setAttribute('aria-hidden','true'); } catch(e) {}
    });

    // Дополнительная страховка для chatModal если он не в исключениях
    if (!exceptIds.includes('chatModal')) {
        const chatModal = D.chatModal();
        if (chatModal) {
            chatModal.classList.remove('open','visible');
            try { chatModal.setAttribute('aria-hidden','true'); } catch(e) {}
        }
    }
    document.body.style.overflow = '';
}


export function openToolsModal(toolsModalEl, openBtnEl) {
    if (!toolsModalEl) return;

    // если чат открыт - не закрываем его
    const chatModal = D.chatModal();
    const except = (chatModal && chatModal.classList.contains('visible')) ? ['chatModal'] : [];
    
    closeAllModals({ exceptIds: except });
    updateBackdropAndPanel();
    toolsModalEl.classList.add('visible','open');
    toolsModalEl.setAttribute('aria-hidden','false');
    document.body.style.overflow = 'hidden';
    setTimeout(() => {
        const close = D.toolsCloseBtn();
        if (close) close.focus();
    }, 0);
}

export function closeToolsModal(toolsModalEl, openBtnEl) {
    if (!toolsModalEl) return;

    // если внутри модалки сейчас находится фокус - переместим его на кнопку открытия синхронно
    try {
        const active = document.activeElement;
        if (active && toolsModalEl.contains(active)) {
            try { openBtnEl?.focus?.(); } catch(e) {}
            try { active.blur?.(); } catch(e) {}
        }
    } catch(e) {}

    toolsModalEl.classList.remove('visible','open');
    toolsModalEl.setAttribute('aria-hidden','true');
    document.body.style.overflow = '';
    setTimeout(()=> openBtnEl?.focus?.(), 0);
}


export function openChatModal() {
    updateBackdropAndPanel();
    const chatModal = D.chatModal();
    if (!chatModal) return;

    chatModal.classList.add('visible','open');
    chatModal.setAttribute('aria-hidden','false');
    const input = D.messageInput();
    if (input) input.focus();
    setTimeout(() => {
        try { scrollChatToBottom(); } catch(e) {}
    }, 100);
}


export async function closeChatModalImpl(savedSearchParams=null) {
    if (window.historyAbort) { 
        try { window.historyAbort.abort(); } catch(e) {} 
        window.historyAbort = null; 
    }
    const chatModal = D.chatModal();
    if (chatModal) {
        chatModal.classList.remove('open','visible');
        chatModal.setAttribute('aria-hidden','true');
    }
    try { history.replaceState(null, '', savedSearchParams || '/project'); } catch(e) {}
    
    // Очистим поле ввода модалки
    try { const mi = D.messageInput?.(); if (mi) mi.value = ''; } catch(e) {}
    try { resetModalTools(); } catch(e) {}

    try {
        // Удалим привязку project/thread у chat-app (если есть)
        const chatApp = D.chatApp();
        if (chatApp) {
            try { delete chatApp.dataset.projectId; } catch(_) {}
            try { delete chatApp.dataset.threadId; } catch(_) {}
        }
    } catch(e) { 
        console.warn('clear chatApp dataset failed', e); 
    }

    // Удаляем сохранённый "last project"
    try { localStorage.removeItem('mixnet_last_project'); } catch(e) {}

    // Попробуем сбросить внутреннюю переменную activeProject (если доступна глобально)
    try { if (typeof window.clearActiveProject === 'function') window.clearActiveProject(); } catch(e) {}

    // Закрываем socket, чтобы будущие сообщения не ушли в старый thread
    try {
        await safeCloseSocket().catch((err) => { console.warn('safeCloseSocket on modal close failed', err); }); 
        try { window.__lastSocket = null; } catch(_) {}
    } catch(e) {}

    // очистить внутренние "последние" id в stream.js, чтобы не подцеплять старый проект
    try { setLastProjectId(null); } catch(e) {}
    try { setLastThreadId(null); } catch(e) {}

    // Обновим состояние кнопки редактирования инструментов (если функция доступна)
    try { 
        if (typeof window.updateEditToolsBtnState === 'function') window.updateEditToolsBtnState(); 
    } catch(e) {}
}


// Рендерить выбранные инструменты внутри chatModal
export async function renderModalTools(projectId) {
    try {
        const chatModal = D.chatModal();
        if (!chatModal) return;
        const messageInput = D.messageInput();

        // Найдём / создадим контейнер
        let container = chatModal.querySelector('.modal-selected-tools');
        if (!container) {
            container = document.createElement('div');
            container.className = 'modal-selected-tools';
        }

        // Вставляем контейнер непосредственно перед whole chat-input-container
        const chatInputContainer = chatModal.querySelector('.chat-input-container');
        if (chatInputContainer && chatInputContainer.parentNode) {
            if (!chatInputContainer.parentNode.contains(container)) {
                chatInputContainer.parentNode.insertBefore(container, chatInputContainer);
            }
        } else if (messageInput && messageInput.parentNode && messageInput.parentNode.contains(messageInput)) {
            if (!messageInput.parentNode.contains(container)) {
                messageInput.parentNode.insertBefore(container, messageInput);
            }
        } else {
            if (!chatModal.contains(container)) chatModal.insertBefore(container, chatModal.firstChild);
        }

        // Загрузим инструменты проекта и отрисуем
        const tools = projectId ? await getProjectTools(projectId) : [];
        container.innerHTML = '';

        const label = document.createElement('div');
        label.textContent = 'Работаем с';
        label.style.fontSize = '13px';
        label.style.color = 'var(--muted)';
        container.appendChild(label);

        const pills = document.createElement('div');
        pills.style.display = 'flex';
        pills.style.gap = '6px';
        pills.style.flexWrap = 'wrap';
        pills.style.alignItems = 'center';
        pills.style.maxWidth = '60%';

        if (Array.isArray(tools) && tools.length) {
            const normalized = tools.map(item => {
                if (!item) return null;
                if (typeof item === 'string') return { id: item, title: item };
                const id = item.id || item.tool || item.name;
                const title = item.title || item.label || item.name || id;
                return { id, title };
            }).filter(Boolean);

            normalized.forEach(t => {
                const p = document.createElement('span');
                p.className = 'tool-pill modal-tool-pill';
                p.dataset.tool = t.id;
                p.textContent = t.title;
                pills.appendChild(p);
            });
        } else {
            const none = document.createElement('div');
            none.textContent = 'Ни один инструмент не подключен';
            none.style.color = 'var(--muted)';
            none.style.fontSize = '13px';
            pills.appendChild(none);
        }
        container.appendChild(pills);

        // Кнопка "Все инструменты"
        let openBtn = container.querySelector('#editProjectToolsBtn');
        if (!openBtn) {
            openBtn = document.createElement('button');
            openBtn.id = 'editProjectToolsBtn';
            openBtn.type = 'button';
            openBtn.className = 'modal-open-tools-btn';
            openBtn.textContent = 'Все инструменты';
            openBtn.style.marginLeft = 'auto';
            openBtn.style.padding = '6px 10px';
            openBtn.style.borderRadius = '6px';
            openBtn.style.fontSize = '13px';
            container.appendChild(openBtn);
        }

        // click -> open tools modal and загрузить инструменты для текущего проекта
        openBtn.onclick = (ev) => {
            ev?.stopPropagation?.();
            try {
                const toolsModal = D.toolsModal();
                openToolsModal(toolsModal, D.openToolsBtn());
                try { 
                    loadProjectToolsIntoModal(projectId, toolsModal); 
                } catch(e) { 
                    console.warn('loadProjectToolsIntoModal failed', e); 
                }
            } catch (e) {
                console.warn('open tools from modal failed', e);
            }
        };
    } catch (e) {
        console.warn('renderModalTools failed', e);
    }
}


export function clearModalTools() {
    try {
        const chatModal = D.chatModal();
        if (!chatModal) return;
        const container = chatModal.querySelector('.modal-selected-tools');
        if (container) container.remove();
    } catch (e) {
        console.warn('clearModalTools failed', e);
    }
}
