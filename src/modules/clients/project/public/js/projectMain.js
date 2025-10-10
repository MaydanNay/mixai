// /project/js/projectMain.js

import { D, refresh } from '/project/js/projectDOM.js';
import { initToolsCards } from '/project/js/projectTools.js';
import { safeCloseSocket } from '/project/js/projectUtils.js';
import { setLastProjectId, setLastThreadId } from '/project/js/projectWS.js';
import { initChatFlow, openConversation, switchAgent, clearActiveProject } from '/project/js/projectChat.js';
import { initSidebarState, addSidebarProject, selectSidebarProject, initEmojiPicker } from '/project/js/projectSidebar.js';
import { loadProjectsList, deleteProjectOnServer, invalidateProjectsList, broadcastProjectsUpdated } from '/project/js/projectManager.js';
import { openToolsModal, closeToolsModal, closeChatModalImpl, updateBackdropAndPanel, clearModalTools } from '/project/js/projectModal.js';

let closeAfterIdleTimer = null;
const IDLE_CLOSE_MS = 60 * 1000;

const onDelete = async (pid, el) => {
    try {
        await deleteProjectOnServer(pid);

        // запомним, был ли выделен удаляемый проект
        const wasSelected = el?.classList?.contains('selected');

        // удаляем элемент из DOM
        try { el.remove(); } catch(e) {}

        // обновляем кэш/события
        try { invalidateProjectsList(); } catch(e) {}
        try { broadcastProjectsUpdated(); } catch(e) {}
        try { refresh('chatsList'); } catch(e) {}

        // если удаляли активный проект — очистим сохранённый last и уйдём на главную
        if (wasSelected) {
            try { localStorage.removeItem('mixnet_last_project'); } catch(e) {}
            try { if (typeof window.closeChatModal === 'function') window.closeChatModal(); } catch(e) {}
            try { await safeCloseSocket(); } catch(e) {}
            window.location.href = '/project';
            return;
        }
    } catch(e) { 
        console.error(e);
        showNotification('Не удалось удалить проект');
    }
};


document.getElementById('editProjectKnowledgeBtn')?.addEventListener('click', (ev) => {
    const projectId = D.chatApp()?.dataset.projectId || null;
    import('/project/js/projectKnowledge.js').then(m => m.openProjectKnowledgeModal(projectId, /* modalEl */ document.getElementById('knowledgeModal'))).catch(()=>{});
});


window.updateEditToolsBtnState = function() {
    const modalBtn = document.querySelector('.modal-open-tools-btn') || document.getElementById('editProjectToolsBtn');
    if (!modalBtn) return;
    
    const pid = D.chatApp()?.dataset.projectId || null;
    if (pid) {
        modalBtn.removeAttribute('aria-disabled');
        modalBtn.disabled = false;
        modalBtn.style.display = '';
    } else {
        modalBtn.setAttribute('aria-disabled', 'true');
        modalBtn.disabled = true;
        modalBtn.style.display = 'none';
    }
}


window.closeChatModal = async function() {
    // скрываем UI
    try { await closeChatModalImpl(); } catch(e) {}

    // Снимем выделение проекта в сайдбаре
    try { selectSidebarProject(null); } catch(e) { console.warn('clear sidebar selection failed', e); }

    // Очистим dataset у chatApp (чтобы кнопки/логика понимали, что проекта нет)
    try {
        const chatApp = D.chatApp();
        if (chatApp) {
            delete chatApp.dataset.projectId;
            delete chatApp.dataset.threadId;
        }
    } catch (e) { 
        console.warn('clear chatApp dataset failed', e); 
    }

    // сбрасываем внутреннее состояние проекта в projectChat (синхронно)
    try { clearActiveProject(); } catch(e) { console.warn('clearActiveProject failed', e); }

    // закрываем socket немедленно, чтобы новые отправки не ушли в старый проект
    try { await safeCloseSocket(); window.__lastSocket = null; } catch(e) { console.warn('safeCloseSocket on modal close failed', e); }
    try { setLastProjectId(null); } catch(e) {}
    try { setLastThreadId(null); } catch(e) {}

    // удалим запись о "last project", чтобы не подхватывалась в дальнейшем
    try { localStorage.removeItem('mixnet_last_project'); } catch(e) {}

    // очистим блок инструментов в модалке
    try { clearModalTools(); } catch(e) {}

    // обновим состояние кнопки "Все инструменты"
    try { window.updateEditToolsBtnState?.(); } catch(e) {}
};


window.addEventListener('load', async () => {
    initSidebarState(D.sidebar());

    // Инициализируем emoji picker для sidebar (делегированно)
    let emojiAPI = null;
    try {
        emojiAPI = initEmojiPicker(D.chatsList());
    } catch(e) { 
        console.warn('initEmojiPicker failed', e); 
    }

    const collapseBtn = D.collapseBtn()
    const newProjectBtn = D.newProjectBtn();
    const appSearch = D.searchInput();
    const toolsModal = D.toolsModal();
    const openToolsBtn = D.openToolsBtn();
    const toolsCloseBtn = D.toolsCloseBtn();
    const chatModal = D.chatModal();
    const sampleBtn = D.sampleBtn();
    const chatAppID = D.chatApp();
    const sidebar = D.sidebar();

    // при старте попробуем отрисовать pinned для last project
    try {
        const last = localStorage.getItem('mixnet_last_project') || 'global';
        import('/chat/js/messageRenderer.js').then(m => m.renderPinnedToolsList(last || 'global')).catch(() => {});
    } catch(e) {}

    // wire collapse button
    if (collapseBtn && sidebar) {
        collapseBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            const is = sidebar.classList.contains('collapsed');
            if (is) {
                document.documentElement.style.setProperty('--sidebar-w', '260px');
                sidebar.classList.remove('collapsed');
                collapseBtn.setAttribute('aria-pressed','false');
                collapseBtn.innerText = '‹';
                try { localStorage.setItem('mixnet_sidebar_collapsed','0'); } catch(e) {}
                requestAnimationFrame(() => updateBackdropAndPanel());
            } else {
                sidebar.classList.add('collapsed');
                collapseBtn.setAttribute('aria-pressed','true');
                collapseBtn.innerText = '›';
                try { localStorage.setItem('mixnet_sidebar_collapsed','1'); } catch(e) {}
                const cw = parseInt(getComputedStyle(document.documentElement).getPropertyValue('--sidebar-collapsed-w')) || 72;
                setTimeout(() => { 
                    document.documentElement.style.setProperty('--sidebar-w', cw + 'px'); 
                    updateBackdropAndPanel(); 
                }, 10);
            }
        });
    }

    // Клик по кнопке "+ Новый проект"
    if (newProjectBtn) {
        newProjectBtn.addEventListener('click', (ev) => {
            ev.preventDefault();
            ev.stopPropagation();
            
            try { selectSidebarProject(null); } catch(e) {}
            try { localStorage.removeItem('mixnet_last_project'); } catch(e) {}

            window.location.href = '/project';
        });
    }

    // tools modal
    if (openToolsBtn) {
        openToolsBtn.addEventListener('click', () => openToolsModal(toolsModal, openToolsBtn));
    }
    if (toolsCloseBtn) {
        toolsCloseBtn.addEventListener('click', () => closeToolsModal(toolsModal, openToolsBtn));
    }
    if (toolsModal) {
        const tb = toolsModal.querySelector('.tools-backdrop');
        if (tb) tb.addEventListener('click', () => closeToolsModal(toolsModal, openToolsBtn));
    }
    initToolsCards(toolsModal, openToolsBtn);
    updateEditToolsBtnState()

    // open/close chat modal
    window.openChatModal = async function(agentId, agentTitle = 'AI-агент', initialText = '', projectInfo = '', projectId = null) {
        if (closeAfterIdleTimer) { clearTimeout(closeAfterIdleTimer); closeAfterIdleTimer = null; }
        if (!agentId) agentId = chatAppID?.dataset.agentId || null;
        
        updateBackdropAndPanel();
        chatModal?.classList.add('visible','open');
        chatModal?.setAttribute('aria-hidden','false');
        if (projectId) {
            if (chatAppID) chatAppID.dataset.projectId = projectId;
        }
        await switchAgent(agentId, agentTitle, initialText, projectInfo);
    };

    // sampleBtn behaviour
    if (sampleBtn) {
        sampleBtn.addEventListener('click', async (ev) => {
            ev.stopPropagation();
            const txt = (appSearch?.value || '').trim();
            if (!txt) return;

            const meta = txt ? 'Поиск' : 'Поиск по источникам';
            const agentTitle = txt.length > 60 ? txt.slice(0, 60) + '…' : txt;

            try {
                // если модалка уже открыта — переключим агента и дождёмся
                if (chatModal?.classList.contains('visible')) {
                    await switchAgent(chatAppID?.dataset.agentId || '', agentTitle, txt, meta);
                } else {
                    await window.openChatModal(chatAppID?.dataset.agentId || '', agentTitle, txt, meta);
                }

                // После успешного открытия — триггерим отправку как будто пользователь нажал кнопку
                // Это запустит существующую логику: создание проекта (если нет), connect WS, отправка и апдейт истории
                try {
                    const sendBtn = D.modalSendBtn();
                    if (sendBtn) {
                        sendBtn.click();
                    } else {
                        console.warn('modalSendBtn not found for auto-send');
                    }
                } catch (err) {
                    console.error('Auto-send failed', err);
                }
            } catch (e) {
                console.error('sampleBtn flow failed', e);
            }
        });
    }

    // Enter в главном поле поиска запускает ту же логику, что и sampleBtn
    if (appSearch && sampleBtn) {
        appSearch.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                sampleBtn.click();
            }
        });
    }

    // suggestions click (delegated)
    document.querySelectorAll('.suggest-item').forEach(el => {
        el.addEventListener('click', () => {
            const txt = el.getAttribute('data-text') || el.innerText;
            if (appSearch) { appSearch.value = txt; appSearch.focus(); }
            el.style.background = "rgba(255,255,255,0.02)";
            setTimeout(()=> el.style.background = "", 300);
        });
    });

    // load projects into sidebar
    try {
        refresh('chatsList');
        await loadProjectsList((p) => {
            addSidebarProject(p, D.chatsList(), openConversation, onDelete);
            try {
                const pid = p.project_id || p.projectId;
                const savedLS = (() => { try { return localStorage.getItem('mixnet_project_emoji_' + pid); } catch(e){ return null; } })();
                const emoji = p.emoji || savedLS || '📝';
                if (emojiAPI?.setEmojiOnItem && pid) emojiAPI.setEmojiOnItem(pid, emoji);
            } catch(e) {}
        }, D.chatsList());


        // восстановим emoji для уже отрисованных элементов
        try { emojiAPI?.renderAllFromStorage?.(); } catch(e) {}

        // Попытка восстановить последний выбранный проект — ТОЛЬКО если сейчас открыт проект
        try {
            const last = localStorage.getItem('mixnet_last_project');
            const currentPid = D.chatApp()?.dataset.projectId || null;
            if (last && currentPid) {
                setTimeout(() => {
                    const el = document.querySelector(`.chat-item[data-project-id="${last}"]`);
                    if (el) selectSidebarProject(last, { scrollIntoView: true, persist: false });
                }, 120);
            } else {
                try { localStorage.removeItem('mixnet_last_project'); } catch(e) {}
                try { selectSidebarProject(null); } catch(e) {}
            }
        } catch (e) { 
            console.warn(e); 
        }
    } catch(e) { 
        console.error('loadProjectsList failed', e); 
    }

    // initialize chat flow (handlers, ws connect)
    try { await initChatFlow(); } catch(e) { console.error('initChatFlow failed', e); }

    // resize handler for backdrop/panel
    let resizeT = null;
    window.addEventListener('resize', () => { clearTimeout(resizeT); resizeT = setTimeout(updateBackdropAndPanel, 140); });
    setTimeout(updateBackdropAndPanel, 50);

    window.addEventListener('storage', async (e) => {
        if (e.key === 'projects-updated') {
            try {
                refresh('chatsList');
                await loadProjectsList((p) => {
                    addSidebarProject(p, D.chatsList(), openConversation, onDelete);
                    try {
                        const pid = p.project_id || p.projectId;
                        const savedLS = (() => { try { return localStorage.getItem('mixnet_project_emoji_' + pid); } catch(e){ return null; } })();
                        const emoji = p.emoji || savedLS || '📝';
                        if (emojiAPI?.setEmojiOnItem && pid) emojiAPI.setEmojiOnItem(pid, emoji);
                    } catch(e) {}
                }, D.chatsList());
                try { emojiAPI?.renderAllFromStorage?.(); } catch(e) {}
            } catch(e) {}
        }
    });

    // Убираем кнопку редактирования инструментов в правой колонке — редактирование доступно только в модалке над полем ввода
    try {
        const rightBtn = document.querySelector('.right #editProjectToolsBtn') || document.getElementById('editProjectToolsBtn');
        if (rightBtn) {
            rightBtn.remove?.();
            if (document.body.contains(rightBtn)) rightBtn.style.display = 'none';
        }
    } catch(e){ 
        console.warn('hide right edit tools btn failed', e); 
    }
});
