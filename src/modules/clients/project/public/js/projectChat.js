// /project/js/projectChat.js

import { D, refresh } from '/project/js/projectDOM.js';
import { getSelectedTools, applyToolsState } from '/project/js/projectTools.js';
import { addSidebarProject, promoteSidebarProject } from '/project/js/projectSidebar.js';
import { initMediaDOM, renderAttachedPreviews, clearAttachedPreviews } from '/chat/js/media.js';
import { updateBackdropAndPanel, renderModalTools } from '/project/js/projectModal.js';
import { safeCloseSocket, scrollChatToBottom, attachInteractionListeners } from '/project/js/projectUtils.js';
import { appendMessage, renderToolBlockUnderMessage, renderPinnedToolsList } from '/chat/js/messageRenderer.js';
import { connectWebSocket, sendWSMessage as wsSendMessage, setLastProjectId, setLastThreadId, makeIdempotencyKey, deliverBufferedMessagesFor, getConnectionState } from '/project/js/projectWS.js';
import { createProjectOnServer, getProjectInfo, loadHistoryProject, deleteProjectOnServer, invalidateProjectsList, broadcastProjectsUpdated, saveProjectTools, saveProjectEmojiToServer, addLocalMessageToCache, invalidateHistory } from '/project/js/projectManager.js';

let connectedAgentId = null;
let activeProjectId = null;
let isSwitching = false;
let creatingProject = false;
let _sendHandlerWired = false;
let _enterHandlerWired = false;

export function clearActiveProject() {
    activeProjectId = null;
}
try { window.clearActiveProject = clearActiveProject; } catch(e) {}

// Слушаем глобальные обновления инструментов
window.addEventListener('project-tools-updated', (ev) => {
    try {
        const d = ev?.detail || {};
        const projectId = d.projectId || null;
        const tools = Array.isArray(d.tools) ? d.tools : [];

        // если это текущий активный проект — применим state и обновим визуальный блок
        if (projectId && projectId === activeProjectId) {
            try { applyToolsState(tools, projectId, null); } catch(e) { console.warn('applyToolsState failed', e); }
            try { renderModalTools(projectId); } catch(e) { console.warn('renderModalTools on update failed', e); }

            // --- тут показываем краткое уведомление об успешном сохранении ---
            const statusEl = document.getElementById('projectToolsStatus');
            if (statusEl) {
                if (statusEl._hideTimeout) { clearTimeout(statusEl._hideTimeout); statusEl._hideTimeout = null; }
                statusEl.textContent = 'Инструменты сохранены';

                // лёгкая визуальная подсказка (опционально)
                statusEl.style.opacity = '1';
                statusEl._hideTimeout = setTimeout(() => {
                    if (statusEl.textContent === 'Инструменты сохранены') statusEl.textContent = '';
                    statusEl._hideTimeout = null;
                }, 2500);
            } else {
                try {
                    const pb = D.projectBody();
                    if (pb) {
                        const tmp = document.createElement('div');
                        tmp.className = 'project-tools-temp-status';
                        tmp.textContent = 'Инструменты сохранены';
                        tmp.style.marginTop = '6px';
                        tmp.style.fontSize = '12px';
                        tmp.style.color = 'var(--muted)';
                        pb.appendChild(tmp);
                        setTimeout(() => { try { tmp.remove(); } catch(e) {} }, 2500);
                    }
                } catch (e){}
            }
        } else {
            // Сохраняем только локально / применяем state — модалка уже сделала POST
            try { applyToolsState(Array.isArray(tools) ? tools : [], projectId, null); } catch(e){ console.warn('applyToolsState (other project) failed', e); }
        }
    } catch (e) {
        console.warn('project-tools-updated handler failed', e);
    }
});

window.addEventListener('project-tools-update-failed', (ev) => {
    try {
        const { projectId, error } = ev.detail || {};
        const statusEl = document.getElementById('projectToolsStatus');
        if (statusEl) {
            statusEl.textContent = 'Ошибка при сохранении инструментов';
            if (statusEl._hideTimeout) clearTimeout(statusEl._hideTimeout);
            statusEl._hideTimeout = setTimeout(() => { statusEl.textContent = ''; statusEl._hideTimeout = null; }, 3500);
        } else {
            const pb = D.projectBody();
            if (pb) {
                const tmp = document.createElement('div');
                tmp.className = 'project-tools-temp-status';
                tmp.textContent = 'Ошибка при сохранении инструментов';
                pb.appendChild(tmp);
                setTimeout(() => tmp.remove(), 3500);
            }
        }
        console.warn('project-tools update failed for', projectId, error);
    } catch(e){ console.warn(e); }
});

// helper: create and wire scroll-to-bottom button for chat
function _ensureScrollTopButton() {
    const chatDialog = document.getElementById('chat-dialog');
    if (!chatDialog) return null;

    let btn = chatDialog.querySelector('.chat-scroll-bottom-btn');
    if (btn) return btn;

    btn = document.createElement('button');
    btn.className = 'chat-scroll-bottom-btn';
    btn.type = 'button';
    btn.title = 'Перейти к последнему сообщению';
    btn.setAttribute('aria-label', 'Перейти к последнему сообщению');

    // icon
    btn.innerHTML = `
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="6 9 12 17 18 9"/>
        </svg>
    `;

    // position relative parent required
    chatDialog.style.position = chatDialog.style.position || 'relative';
    chatDialog.appendChild(btn);

    const chatMessages = document.getElementById('chat-messages');
    if (!chatMessages) return btn;

    const SHOW_THRESHOLD = 60;

    function isAtBottom() {
        const epsilon = 4;
        return (chatMessages.scrollHeight - chatMessages.clientHeight - (chatMessages.scrollTop || 0)) <= (SHOW_THRESHOLD + epsilon);
    }

    function handleScroll() {
        if (!chatMessages) return;
        const distToBottom = chatMessages.scrollHeight - chatMessages.clientHeight - (chatMessages.scrollTop || 0);
        if (distToBottom > SHOW_THRESHOLD) {
            btn.classList.add('show');
            btn.classList.remove('hidden');
        } else {
            btn.classList.remove('show');
            btn.classList.add('hidden');
        }
    }

    // click -> scroll to bottom of messages smoothly
    btn.addEventListener('click', () => {
        if (!chatMessages) return;
        try {
            chatMessages.scrollTo({ top: chatMessages.scrollHeight, behavior: 'smooth' });
        } catch (e) {
            chatMessages.scrollTop = chatMessages.scrollHeight;
        }
        btn.classList.remove('show');
        btn.classList.add('hidden');
    });

    // show/hide on scroll of messages container
    // ensure container is scrollable (overflow auto)
    chatMessages.style.overflowY = chatMessages.style.overflowY || 'auto';
    // debounce scroll handler slightly for perf
    let scrollTimer = null;
    chatMessages.addEventListener('scroll', () => {
        if (scrollTimer) clearTimeout(scrollTimer);
        scrollTimer = setTimeout(() => { handleScroll(); scrollTimer = null; }, 60);
    }, { passive: true });

    // initial check (call after history loaded)
    setTimeout(handleScroll, 120);

    // expose small API
    btn._refresh = handleScroll;
    return btn;
}

// call this once during init
function ensureChatScrollTopButtonWired() {
    try {
        const btn = _ensureScrollTopButton();
        if (btn) window._chatScrollTopBtn = btn;
    } catch (e) { console.warn('init scroll-top btn failed', e); }
}


export async function openConversation(projectId, title = 'Проект', projectInfo = '') {
    if (!projectId) return;

    const chatModal = D.chatModal();
    const chatApp = D.chatApp();
    const chatMessages = D.chatMessages();
    const messageInput = D.messageInput();
    const projectMeta = D.projectMeta();
    const modalAgentName = D.modalAgentName();
    const modalAgentRole = D.modalAgentRole();
    
    refresh('modalAgentEmoji');
    const modalAgentEmoji = D.modalAgentEmoji?.();

    // слушаем изменения эмоджи (picker диспатчит событие)
    try {
        if (!window._projectEmojiListenerWired) {
            window._projectEmojiListenerWired = true;
            window.addEventListener('project-emoji-changed', (ev) => {
                const { projectId: pid, emoji } = ev.detail || {};
                const currentPid = activeProjectId || (D.chatApp()?.dataset.projectId) || null;
                if (!pid || pid !== currentPid) return;
                const el = D.modalAgentEmoji?.();
                if (el) el.textContent = emoji || '📝';
            });
        }
    } catch(e) {}

    activeProjectId = projectId;
    try { updateEditToolsBtnState?.(); } catch(e) {}
    try { setLastProjectId(activeProjectId); } catch(e) {}

    if (chatApp) {
        chatApp.dataset.agentId = connectedAgentId;
        chatApp.dataset.projectId = projectId;
    }
    if (modalAgentName) modalAgentName.textContent = title;
    if (modalAgentRole) modalAgentRole.textContent = 'Помощник проекта';
    if (projectMeta) projectMeta.textContent = projectInfo || `Project:${projectId}`;
    if (chatMessages) chatMessages.innerHTML = '';
    ensureChatScrollTopButtonWired();

    try {
        const meta = await getProjectInfo(projectId);
        
        try {
            // Устанонавливаем emoji проекта
            const serverEmoji = meta?.emoji || null;
            const key = 'mixnet_project_emoji_' + (projectId || '');
            const finalEmoji = serverEmoji || (localStorage.getItem(key) || '📝');
            const el = modalAgentEmoji || D.modalAgentEmoji?.();
            if (el && el.textContent !== finalEmoji) el.textContent = finalEmoji;
            if (serverEmoji) try { localStorage.setItem(key, serverEmoji); } catch(e) {}
        } catch(e) {}

        if (meta) {
            if (chatApp) {
                if (meta.thread_id) {
                    chatApp.dataset.threadId = meta.thread_id;
                    renderPinnedToolsList(activeProjectId || 'global');
                    try { setLastThreadId(meta.thread_id); } catch(e) {}
                    await safeCloseSocket();
                    if (!window.__lastSocket || window.__lastSocket.readyState !== WebSocket.OPEN) {
                        await connectWebSocket(connectedAgentId, false, activeProjectId, meta.thread_id);
                    }

                    // выпустим буферизованные сообщения (и по thread, и по project)
                    try { deliverBufferedMessagesFor(`thread:${meta.thread_id}`); } catch(e) {}
                    try { deliverBufferedMessagesFor(`project:${activeProjectId}`); } catch(e) {}
                }
                if (meta.agent_id) chatApp.dataset.agentId = meta.agent_id;
            }

            // Применим инструменты проекта в DOM и покажем их в projectBody
            try {
                const toolsFromMeta = Array.isArray(meta.tools) ? meta.tools : (meta?.tools || []);
                applyToolsState(toolsFromMeta, projectId, null);
                try { 
                    renderModalTools(projectId); 
                } catch(e) { 
                    console.warn('renderModalTools failed', e); 
                }
                try { window.updateEditToolsBtnState?.(); } catch(e) {}
            } catch (e) {
                console.warn('apply/render tools in openConversation failed', e);
            }
        }
    } catch (e) { 
        console.warn('project info fetch failed', e); 
    }

    // Загружаем историю проекта
    try { invalidateHistory(projectId); } catch(e) { console.warn('invalidateHistory failed', e); }
    const history = await loadHistoryProject(projectId);
    history.forEach(msg => {
        const m = {
            text_response: msg.text_response || msg.content || '',
            attachments: msg.attachments || [],
            project_id: msg.project_id || msg.projectId || activeProjectId,
            thread_id: msg.thread_id || msg.threadId || chatApp.dataset.threadId || null,
        };
        m.tools = msg.tools || [];
        if (msg.attachments) m.attachments = msg.attachments;
        const el = appendMessage(m, msg.role || 'user', msg.created_at || Date.now());
        if (m && m.tools && Array.isArray(m.tools) && m.tools.length) {
            renderToolBlockUnderMessage(el, m.tools, activeProjectId || 'global');
        }
    });
    scrollChatToBottom();
    // после отрисовки истории
    if (window._chatScrollTopBtn && typeof window._chatScrollTopBtn._refresh === 'function') {
        window._chatScrollTopBtn._refresh();
    } else {
        ensureChatScrollTopButtonWired();
    }

    // после загрузки истории:
    try {
        const thread = chatApp.dataset.threadId || null;
        if (thread) deliverBufferedMessagesFor(`thread:${thread}`);
        else if (activeProjectId) deliverBufferedMessagesFor(`project:${activeProjectId}`);
    } catch(e) { 
        console.warn('deliverBufferedMessagesFor failed', e); 
    }

    updateBackdropAndPanel();
    try { updateEditToolsBtnState?.(); } catch(e) {}
    if (chatModal) chatModal.classList.add('visible','open');
    if (chatModal) chatModal?.setAttribute('aria-hidden','false');
    if (messageInput) messageInput.focus();
}


export async function switchAgent(agentId, agentTitle = 'AI-агент', initialText = '', projectInfo = '') {
    if (!agentId) return;
    if (isSwitching) return;

    const chatApp = D.chatApp();
    const modalAgentName = D.modalAgentName();
    const modalAgentRole = D.modalAgentRole();
    const projectMeta = D.projectMeta();
    const projectBody = D.projectBody();
    const messageInput = D.messageInput();

    refresh('modalAgentEmoji');

    isSwitching = true;

    try {
        connectedAgentId = agentId;

        if (chatApp) {
            chatApp.dataset.agentId = agentId;
            if (activeProjectId) chatApp.dataset.projectId = activeProjectId;
        }
        if (modalAgentName) modalAgentName.textContent = agentTitle;
        if (modalAgentRole) modalAgentRole.textContent = 'Помощник проекта';
        if (projectMeta) projectMeta.textContent = projectInfo || `Agent:${connectedAgentId}`;

        try { 
            history.replaceState(null, '', '?agent_id=' + encodeURIComponent(connectedAgentId)); 
        } catch(e) {}
        
        try {
            await safeCloseSocket();
            const currentThread = chatApp?.dataset.threadId || null;
            if (!window.__lastSocket || window.__lastSocket.readyState !== WebSocket.OPEN) {
                await connectWebSocket(connectedAgentId, false, activeProjectId, currentThread);
            }
        } catch (e) { 
            console.error('WS connect error', e); 
        }

        try { initMediaDOM(); renderAttachedPreviews(); } catch (e) {}

        if (initialText && messageInput) {
            messageInput.value = initialText;
            messageInput.focus();
        } else {
            messageInput?.focus();
        }
    } finally {
        isSwitching = false;
    }
}


export function wireSendHandler() {
    const modalSendBtn = D.modalSendBtn();
    if (!modalSendBtn) return;
    if (_sendHandlerWired) return;
    _sendHandlerWired = true;
    
    const chatApp = D.chatApp();
    const chatModal = D.chatModal();

    modalSendBtn.addEventListener('click', async () => {
        if (creatingProject) return;

        try {
            const txtEl = D.messageInput();
            const txt = (txtEl?.value || '').trim();
            if (!txt) return;

            const domProjectId = chatApp?.dataset.projectId || null;
            let projectIdToUse = activeProjectId || domProjectId;
            let threadIdForSend = chatApp?.dataset.threadId || null;

            // if (!connectedAgentId) {
            //     const pageAgent = chatApp?.dataset.agentId || '';
            //     if (pageAgent) {
            //         connectedAgentId = pageAgent;
                    
            //         const currentThread = D.chatApp()?.dataset.threadId || null;
            //         if (window.__lastSocket && window.__lastSocket.readyState === WebSocket.OPEN && currentThread && currentThread !== threadId) {
            //             try { await safeCloseSocket(); } catch(e){ console.warn('safeCloseSocket before reconnect failed', e); }
            //             await new Promise(res => setTimeout(res, 120));
            //             await connectWebSocket(connectedAgentId, false, projectIdToUse, threadId);
            //         } else if (!window.__lastSocket || window.__lastSocket.readyState !== WebSocket.OPEN) {
            //             await connectWebSocket(connectedAgentId, false, projectIdToUse, threadId);
            //         }
            //     } else {
            //         console.warn('No agent id available to connect WS');
            //     }
            // }

            // Ставим connectedAgentId если отсутствует — не пытаемся подключаться раньше времени
            if (!connectedAgentId) {
                const pageAgent = chatApp?.dataset.agentId || '';
                if (pageAgent) {
                    connectedAgentId = pageAgent;
                } else {
                    console.warn('No agent id available to connect WS');
                }
            }

            // Создаем проект
            if (!projectIdToUse) {
                creatingProject = true;
                modalSendBtn.disabled = true;
                try {
                    const projectTitle = txt.substring(0, 60) || 'Новый проект';

                    // Получаем временно выбранные инструменты
                    let pendingTools = [];
                    try {
                        pendingTools = getSelectedTools();
                        if (!Array.isArray(pendingTools)) pendingTools = [];
                    } catch (e) {
                        pendingTools = [];
                    }

                    const created = await createProjectOnServer({ 
                        project_title: projectTitle, 
                        project_name: projectTitle, 
                        agent_id: connectedAgentId,
                        tools: pendingTools,
                    });

                    const pid = created?.project_id || null;
                    if (!created || !pid) {
                        showNotification('Не удалось создать проект на сервере');
                        creatingProject = false;
                        modalSendBtn.disabled = false;
                        return;
                    }

                    activeProjectId = pid;
                    projectIdToUse = pid;

                    // гарантированно установить last ids в stream
                    try { setLastProjectId(pid); } catch(e) {}
                    try { setLastThreadId(created.thread_id || threadIdForSend || null); } catch(e) {}

                    if (chatApp) {
                        chatApp.dataset.projectId = activeProjectId;
                        if (created.thread_id) {
                            chatApp.dataset.threadId = created.thread_id;
                            threadIdForSend = created.thread_id;
                            try { setLastThreadId(threadIdForSend); } catch(e) {}
                        }
                    }

                    // Закрываем старый сокет и форсим новое подключение к целевому project/thread
                    try { await safeCloseSocket(); } catch(e) {}
                    await new Promise(res => setTimeout(res, 150));
                    console.info('FORCE CONNECT after create: agent=', connectedAgentId, 'project=', pid, 'thread=', threadIdForSend);
                    await connectWebSocket(connectedAgentId, true, pid, threadIdForSend);

                    try { 
                        const key = 'mixnet_project_emoji_' + pid;
                        if (!localStorage.getItem(key)) localStorage.setItem(key, '📝');
                        try {
                            const emojiToSend = (localStorage.getItem(key) || '📝').slice(0,4);
                            await saveProjectEmojiToServer(pid, emojiToSend);
                            try { invalidateProjectsList(); } catch(e) {}
                            try { broadcastProjectsUpdated(); } catch(e) {}
                        } catch(e) {
                            console.warn('saveProjectEmoji on create failed', e);
                        }
                    } catch(e) {}

                    // Переносим временные инструменты в per-project storage и сохраняем на сервер атомарно.
                    try {
                        let finalTools = pendingTools;

                        if (pendingTools && pendingTools.length) {
                            const saveRes = await saveProjectTools(pid, pendingTools);
                            if (saveRes && Array.isArray(saveRes.tools)) finalTools = saveRes.tools;
                        }

                        // Переносим временный ключ -> per-project key через утилиту (applyToolsState)
                        try {
                            applyToolsState(finalTools || [], pid, null);
                            try { localStorage.removeItem('mixnet_selected_tools'); } catch(e) {}
                        } catch (e) {
                            console.warn('applyToolsState after create failed', e);
                        }
                    } catch (e) {
                        console.warn('post-create saveProjectTools failed', e);
                    }

                    if (chatApp) {
                        chatApp.dataset.projectId = activeProjectId;
                        if (created.thread_id) {
                            chatApp.dataset.threadId = created.thread_id;
                            threadIdForSend = created.thread_id;
                            try { setLastThreadId(threadIdForSend); } catch(e) {}
                        }
                    }

                    try { setLastProjectId(pid); } catch(e) {}

                    // await safeCloseSocket();
                    // await new Promise(res => setTimeout(res, 150));
                    // if (!window.__lastSocket || window.__lastSocket.readyState !== WebSocket.OPEN) {
                    //     await connectWebSocket(connectedAgentId, false, pid, threadIdForSend);
                    // }
                    // await connectWebSocket(connectedAgentId, true, pid, threadIdForSend);

                    try { deliverBufferedMessagesFor(created.thread_id || pid); } catch(e) {}
                    
                    invalidateProjectsList();
                    broadcastProjectsUpdated();
                    refresh('chatsList');
                    const createdEmoji = (localStorage.getItem('mixnet_project_emoji_' + activeProjectId) || '📝');
                    addSidebarProject({ projectId: activeProjectId, projectTitle: created.title || projectTitle, subtitle: 'Только что', select: true, emoji: createdEmoji },
                        D.chatsList(), 
                        openConversation, async (pid, el) => {
                            try {
                                await deleteProjectOnServer(pid);
                                el.remove();
                            } catch (err) { 
                                console.error('delete failed', err); 
                                showNotification('Не удалось удалить проект'); 
                            }
                        }
                    );
                    try { selectSidebarProject(activeProjectId, { scrollIntoView: false, persist: true }); } catch(e) {}
                } catch (err) {
                    console.error('create project failed', err);
                    showNotification('Не удалось создать проект: ' + (err.message || err));
                    creatingProject = false;
                    modalSendBtn.disabled = false;
                    return;
                } finally {
                    creatingProject = false;
                    modalSendBtn.disabled = false;
                }
            }

            if (!connectedAgentId) {
                const pageAgent = chatApp?.dataset.agentId || '';
                if (pageAgent) {
                    connectedAgentId = pageAgent;
                    try { 
                        if (!window.__lastSocket || window.__lastSocket.readyState !== WebSocket.OPEN) {
                            await connectWebSocket(connectedAgentId, false, activeProjectId);
                        }
                    } catch(e){ 
                        console.error('connect ws failed', e); 
                    }
                } else {
                    console.warn('No agent id available to connect WS');
                }
            }

            if (!chatModal?.classList.contains('visible')) {
                await openConversation(activeProjectId, document.querySelector(`.chat-item[data-project-id="${activeProjectId}"] .chat-title`)?.innerText || 'Проект', `Проект`);
            }

            try {
                renderModalTools(activeProjectId);
            } catch (e) {
                console.warn('renderModalTools after open failed', e);
            }

            let threadId = chatApp?.dataset.threadId || threadIdForSend || null;
            try {
                if (!threadId && projectIdToUse) {
                    const info = await getProjectInfo(projectIdToUse);
                    if (info?.thread_id) {
                        try {
                            setLastThreadId(info.thread_id);
                            chatApp.dataset.threadId = info.thread_id;
                            threadId = info.thread_id;
                        } catch(e) { 
                            console.warn('setLastThreadId failed', e); 
                        }
                    } else {
                        showNotification('Ожидается thread_id проекта. Повторите отправку через секунду.');
                        return;
                    }
                }
            } catch (e) {
                console.warn('thread_id fetch failed', e);
                if (!threadId) { 
                    showNotification('Ожидается thread_id проекта. Повторите отправку через секунду.'); 
                    return; 
                }
            }

            // === гарантия: подключены к нужному thread/project перед отправкой ===
            try {
                const targetThread = threadId || null;
                const targetProject = projectIdToUse || null;

                // если есть открытый сокет, но он подключён к другому thread — форс-закрываем
                const currentThread = D.chatApp()?.dataset.threadId || null;
                if (window.__lastSocket && window.__lastSocket.readyState === WebSocket.OPEN && currentThread && targetThread && currentThread !== targetThread) {
                    try { await safeCloseSocket(); } catch (e) { console.warn('safeCloseSocket before forced reconnect failed', e); }
                    window.__lastSocket = null;
                    await new Promise(res => setTimeout(res, 120));
                }

                // если сокет закрыт — подключаемся к целевому thread/project
                if (!window.__lastSocket || window.__lastSocket.readyState !== WebSocket.OPEN) {
                    if (!connectedAgentId) {
                        connectedAgentId = D.chatApp()?.dataset.agentId || connectedAgentId;
                    }
                    console.info('ENSURE CONNECT before send: agent=', connectedAgentId, 'targetProject=', targetProject, 'targetThread=', targetThread);
                    await connectWebSocket(connectedAgentId, true, targetProject, targetThread);

                    // после успешного подключения синхронизируем UI-dataset (на всякий случай)
                    try {
                        if (targetThread) {
                            chatApp.dataset.threadId = targetThread;
                            setLastThreadId(targetThread);
                        } else if (targetProject && !chatApp.dataset.threadId) {
                            // оставляем thread null, но фиксируем проект
                            // chatApp.dataset.projectId = targetProject; // уже должен быть установлен ранее
                        }
                    } catch(e) { 
                        console.warn('sync dataset after connect failed', e); 
                    }
                }
            } catch (e) {
                console.error('Failed to ensure websocket connection for target thread/project', e);
                showNotification('Не удалось подключиться к WebSocket. Попробуйте ещё раз.');
                return;
            }

            const idKey = makeIdempotencyKey();
            appendMessage({
                text_response: txt,
                idempotency_key: idKey,
                __local: true,
                project_id: projectIdToUse || null,
                thread_id: threadId || null,
                agent_id: connectedAgentId || null
            }, 'user', Date.now());

            const localMsg = {
                text_response: txt,
                attachments: [],
                project_id: projectIdToUse,
                thread_id: threadId || null,
                idempotency_key: idKey,
                created_at: new Date().toISOString(),
                __local: true,
                role: 'user'
            };

            // Сбрасываем кеш истории для проекта, чтобы при следующем открытии мы подгрузили актуальную историю с сервера
            try { invalidateHistory(projectIdToUse); } catch(e) { console.warn('invalidateHistory after send failed', e); }

            scrollChatToBottom();

            try {
                promoteSidebarProject(
                    projectIdToUse, { 
                        projectTitle: document.querySelector(`.chat-item[data-project-id="${projectIdToUse}"] .chat-title`)?.innerText || 'Проект', 
                        subtitle: 'Только что', 
                        select: true 
                    }
                );
            } catch(e) { 
                console.warn('promoteSidebarProject failed', e); 
            }

            // Очищаем input и превью вложений сразу
            try {
                if (txtEl) txtEl.value = '';
                try { clearAttachedPreviews(); } catch(e){
                    const ap = document.querySelector('.attached-previews') || document.getElementById('attached-media-container');
                    if (ap) ap.innerHTML = '';
                }
            } catch (e) {
                console.warn('Failed to clear input/attachments after optimistic append', e);
            }

            // try {
            //     if (!window.__lastSocket || window.__lastSocket.readyState !== WebSocket.OPEN) {
            //         await connectWebSocket(connectedAgentId, false, projectIdToUse, threadId);
            //     }
            // } catch (err) {
            //     console.error('WS connect failed', err);
            //     showNotification('Не удалось подключиться к WebSocket. Повторите попытку.');
            //     const localEl = document.querySelector(`.chat-message.user[data-idempotency="${idKey}"]`);
            //     if (localEl) localEl.classList.add('failed');
            //     return;
            // }

            // helper: ждём, пока window.__lastSocket станет OPEN
            async function waitForSocketOpen(timeout = 2000) {
                const start = Date.now();
                while (Date.now() - start < timeout) {
                    try {
                        const s = window.__lastSocket;
                        if (s && s.readyState === WebSocket.OPEN) return true;
                    } catch (_) {}
                    await new Promise(r => setTimeout(r, 50));
                }
                return false;
            }

            const connState = getConnectionState ? getConnectionState() : null;
            // строгая проверка (учитываем и null)
            if (!connState || String(connState.projectId || '') !== String(projectIdToUse || '') || String(connState.threadId || '') !== String(threadId || '')) {
                console.info('Connection mismatch detected. Forcing reconnect to:', projectIdToUse, threadId);
                try {
                    await connectWebSocket(connectedAgentId, true, projectIdToUse, threadId);
                    const ok = await waitForSocketOpen(2000);
                    if (!ok) {
                        console.warn('Socket did not become OPEN after forced connect');
                        throw new Error('socket_open_timeout');
                    }
                    // короткая стабилизация
                    await new Promise(r => setTimeout(r, 80));
                } catch (e) {
                    console.warn('Forced reconnect before send failed', e);
                    showNotification('Не удалось подключиться к WebSocket перед отправкой. Попробуйте ещё раз.');
                    return;
                }
            }

            console.info('ABOUT TO SEND: projectIdToUse=', projectIdToUse, 'threadId=', threadId, 'connectedAgentId=', connectedAgentId, 'idempotency=', idKey);

            try {
                const ack = await wsSendMessage(
                    txt, [],
                    connectedAgentId,
                    null,
                    projectIdToUse,
                    threadId,
                    25000,
                    idKey
                );
                if (ack) {
                    const ackThread = ack.message?.thread_id || ack.thread_id || null;
                    if (ackThread) {
                        try { 
                            setLastThreadId(ackThread); 
                            chatApp.dataset.threadId = ackThread; 
                        } catch(e) {}
                    }
                    // Обновим подпись в сайдбаре (время/статус)
                    try {
                        promoteSidebarProject(projectIdToUse, { subtitle: 'Только что', select: true });
                    } catch(e) {}
                }
            } catch (err) {
                console.error('send or ack failed', err);
                txtEl.value = txt
                showNotification('Не удалось отправить сообщение. Попробуйте ещё раз.');
                const localEl = document.querySelector(`.chat-message.user[data-idempotency="${idKey}"]`);
                if (localEl) localEl.classList.add('failed');
                return;
            }
        } catch (e) {
            console.error('send failed', e);
        }
    });
}


export function wireEnterKeyHandler() {
    if (_enterHandlerWired) return;
    _enterHandlerWired = true;

    if (!D.messageInput()) return;
    D.messageInput().addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            D.modalSendBtn()?.click();
        }
    });
}


export async function initChatFlow() {
    attachInteractionListeners();
    wireSendHandler();
    wireEnterKeyHandler();
    ensureChatScrollTopButtonWired();

    const chatAppEl = D.chatApp();
    try {
        const initialAgentId = chatAppEl?.dataset.agentId || '';
        if (initialAgentId) {
            connectedAgentId = initialAgentId;
            if (!window.__lastSocket || window.__lastSocket.readyState !== WebSocket.OPEN) {
                await connectWebSocket(connectedAgentId, false);
            }
        }
    } catch(e) { 
        console.error(e); 
    }
}