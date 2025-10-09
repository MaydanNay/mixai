// /project/js/projectTools.js

import { D } from '/project/js/projectDOM.js';
import { getProjectTools, saveProjectTools } from '/project/js/projectManager.js';

const SELECTED_TOOLS_KEY = 'mixnet_selected_tools';

function _keyFor(projectId) {
    return projectId ? `${SELECTED_TOOLS_KEY}:${projectId}` : SELECTED_TOOLS_KEY;
}
export function getSelectedTools(projectId = null) {
    try { return JSON.parse(localStorage.getItem(_keyFor(projectId)) || '[]'); } catch(e) { return []; }
}
export function saveSelectedTools(arr = [], projectId = null) {
    try { localStorage.setItem(_keyFor(projectId), JSON.stringify(arr)); } catch(e) {}
}

// helpers
function _toolsToIds(tools) {
    return (Array.isArray(tools) ? tools : []).map(t => {
        if (typeof t === 'string') return t;
        if (t && typeof t === 'object') return t.id || t.tool || t.name || String(t);
        return String(t);
    }).filter(Boolean);
}

function _toolsToMap(tools) {
    const map = new Map();
    (Array.isArray(tools) ? tools : []).forEach(t => {
        if (typeof t === 'string') {
            map.set(t, { id: t, title: t });
        } else if (t && typeof t === 'object') {
            const id = t.id || t.tool || t.name;
            const title = t.title || t.label || t.name || id;
            map.set(id, { id, title });
        }
    });
    return map;
}

// Обработка Gmail
document.getElementById('connectGmailBtn')?.addEventListener('click', async () => {
    const projectId = D.chatApp()?.dataset.projectId || null;
    const btn = document.getElementById('connectGmailBtn');
    if (btn) btn.disabled = true;

    try {
        const resp = await fetch('/integrations/gmail/status', { credentials: 'same-origin' });
        if (!resp || !resp.ok) {
            showNotification('Интегрируйте Gmail для использования этого инструмента');
            return;
        }
        const js = await resp.json();
        if (js && js.connected) {
            updateToolCTA(document, 'gmail', true);
            ensureSourcePill('gmail', 'Gmail');

            let cur = [];
            try { cur = projectId ? getSelectedTools(projectId) : getSelectedTools(); } catch(e) { cur = []; }
            if (!cur.includes('gmail')) cur.push('gmail');
            try { saveSelectedTools(cur, projectId); } catch(e){}

            if (projectId) {
                try {
                    await saveProjectTools(projectId, cur);
                    showNotification('Gmail инструмент подключён к проекту');
                    window.dispatchEvent(new CustomEvent('project-tools-updated', { detail: { projectId, tools: cur } }));
                } catch (e) {
                    console.warn('saveProjectTools (gmail) failed', e);
                    showNotification('Gmail подключён, но не удалось сохранить на сервере');
                }
            } else {
                showNotification('Gmail подключён. Откройте проект, чтобы привязать инструмент к проекту.');
            }
        } else {
            showNotification('Интегрируйте Gmail, чтобы использовать этот инструмент');
        }
    } catch (e) {
        console.warn('check gmail status failed', e);
        showNotification('Не удалось проверить статус Gmail. Попробуйте позже.');
    } finally {
        if (btn) btn.disabled = false;
    }
});



// Обработка календаря
document.getElementById('connectCalendarBtn')?.addEventListener('click', () => {
    updateToolCTA(document, 'calendar', true);
    ensureSourcePill('calendar', 'Календарь');
    const projectId = D.chatApp()?.dataset.projectId || null;
    if (projectId) {
        const cur = getSelectedTools(projectId);
        if (!cur.includes('calendar')) cur.push('calendar');
        saveProjectTools(projectId, cur).then(() => {
            showNotification('Календарь подключён к проекту');
        }).catch(() => {});
    } else{ 
        showNotification('Календарь подключён. Откройте проект, чтобы привязать инструмент к проекту.');
    }
});


// debounce util
function debounceAsync(fn, wait = 600) {
    let timer = null;
    let lastArgs = null;
    let lastThis = null;
    let pending = null;

    async function callNow() {
        if (!lastArgs) return;
        const args = lastArgs;
        lastArgs = null;
        pending = fn.apply(lastThis, args);

        try { 
            return await pending; 
        } finally { 
            pending = null; 
        }
    }

    const wrapper = function(...args) {
        lastArgs = args;
        lastThis = this;
        if (timer) clearTimeout(timer);
        timer = setTimeout(() => { timer = null; callNow(); }, wait);
    };
    wrapper.cancel = () => { if (timer) { clearTimeout(timer); timer = null; } lastArgs = null; };
    wrapper.flush = async (...args) => {
        if (args && args.length) {
            lastArgs = args;
            lastThis = this;
        }
        if (timer) { clearTimeout(timer); timer = null; }
        return await callNow();
    };
    return wrapper;
}

let _pillsClickWired = false;

// Обновляет кнопку у карточки инструмента
function updateToolCTA(rootEl, tool, connected) {
    const selectorRoot = rootEl || document;
    const card = selectorRoot.querySelector(`.tool-card[data-tool="${tool}"]`);
    if (!card) return;

    const cta = card.querySelector('.tool-cta');
    if (!cta) return;

    if (connected) {
        cta.classList.add('connected');
        cta.textContent = 'Подключен';
        cta.setAttribute('aria-pressed','true');
        cta.disabled = false;
    } else {
        cta.classList.remove('connected');
        cta.textContent = 'Подключить';
        cta.removeAttribute('aria-pressed');
        cta.disabled = false;
    }
}

// Обновляет все CTA на основании списка tools
function markCTAsFromList(rootEl, tools) {
    (rootEl || document).querySelectorAll('.tool-cta').forEach(btn => {
        btn.classList.remove('connected');
        btn.textContent = 'Подключить';
        btn.disabled = false;
        btn.removeAttribute('aria-pressed');
    });
    const ids = _toolsToIds(tools);
    (ids || []).forEach(t => updateToolCTA(rootEl, t, true));
}


function markPillsFromList(rootEl, tools) {
    const root = rootEl || document;

    // Сначала убираем selected у всех
    root.querySelectorAll('.sources .pill.selected').forEach(p => {
        p.classList.remove('selected');
        p.setAttribute('aria-pressed', 'false');
    });

    // Удалим динамические pills, которых нет в tools
    try {
        const known = new Set(_toolsToIds(tools));
        Array.from(root.querySelectorAll('.sources .pill[data-dynamic="1"]')).forEach(p => {
            const id = p.dataset.tool;
            if (!known.has(String(id))) p.remove();
        });
    } catch(e) {}

    // Пометить существующие pills по id
    const ids = _toolsToIds(tools);
    ids.forEach(t => {
        const p = (rootEl || document).querySelector(`.sources .pill[data-tool="${t}"]`);
        if (p) {
            p.classList.add('selected');
            p.setAttribute('aria-pressed', 'true');
        } else {
            // если pill отсутствует — создаём (label из map, если есть)
            const map = _toolsToMap(tools);
            const label = (map.get(t) && map.get(t).title) || t;
            ensureSourcePill(t, label);
            const newP = document.querySelector(`.sources .pill[data-tool="${t}"]`);
            if (newP) {
                newP.classList.add('selected');
                newP.setAttribute('aria-pressed', 'true');
            }
        }
    });

    markCTAsFromList(rootEl, tools);
}


// UI helper: обеспечить, что в .sources есть pill с data-tool (если нет — создаём)
function ensureSourcePill(toolId, label = null) {
    try {
        const sources = document.querySelector('.sources');
        if (!sources) return;

        // если уже есть - ничего не делаем
        if (sources.querySelector(`.pill[data-tool="${toolId}"]`)) return;

        // Найдём кнопку "Все инструменты" чтобы вставить до неё (чтобы новые pills не прятались в конец)
        const openBtn = sources.querySelector('#openToolsBtn');
        const pill = document.createElement('div');
        pill.className = 'pill';
        pill.dataset.tool = toolId;
        pill.dataset.dynamic = '1';
        pill.textContent = label || toolId;
        pill.title = label || toolId;

        // --- accessibility: сделать фокусируемым и понятным для screen reader ---
        pill.tabIndex = 0;
        pill.setAttribute('role', 'button');
        pill.setAttribute('aria-pressed', 'false');

        // Вставляем прямо перед кнопкой "Все инструменты"
        if (openBtn) sources.insertBefore(pill, openBtn);
        else sources.appendChild(pill);
    } catch (e) {
        console.warn('ensureSourcePill failed', e);
    }
}

// Удалить pill
function removeSourcePill(toolId) {
    try {
        const p = document.querySelector(`.sources .pill[data-tool="${toolId}"]`);
        if (!p) return;
        if (p.dataset.dynamic === '1') p.remove();
    } catch (e) {
        console.warn('removeSourcePill failed', e);
    }
}

// загрузить tools через projectManager.getProjectTools и отметить pill'ы
export async function loadProjectToolsIntoModal(projectId, toolsModalEl = null) {
    if (!projectId) return [];

    try {
        const tools = await getProjectTools(projectId);

        // Обновляем pills в основном документе
        markPillsFromList(null, tools);

        // Обновляем CTA внутри модалки
        markCTAsFromList(toolsModalEl, tools);

        saveSelectedTools(_toolsToIds(tools), projectId);
        return tools;
    } catch (e) {
        console.warn('loadProjectToolsIntoModal failed', e);
        return [];
    }
}

// Применяет список инструментов к DOM и сохраняет локально
export function applyToolsState(tools = [], projectId = null, toolsModalEl = null) {
    try {
        // Обновляем pills и CTA внутри модалки
        markPillsFromList(null, tools);
        markCTAsFromList(toolsModalEl, tools);

        // Сохраняем в per-project localStorage
        const idsToSave = _toolsToIds(Array.isArray(tools) ? tools : []);
        saveSelectedTools(idsToSave, projectId);
    } catch (e) {
        console.warn('applyToolsState failed', e);
    }
}

// безопасное закрытие модалки: переносим фокус на кнопку открытия перед скрытием
function safeCloseToolsModal(toolsModal, openToolsBtn) {
    try {
        const active = document.activeElement;
        if (toolsModal && toolsModal.contains(active)) openToolsBtn?.focus?.();
    } catch (e){}

    if (!toolsModal) return;
    toolsModal.classList.remove('visible','open');
    toolsModal.setAttribute('aria-hidden','true');
    document.body.style.overflow = '';
}

export function initToolsCards(toolsModal, openToolsBtn) {
    if (!toolsModal) return;

    const opener = openToolsBtn || D.openToolsBtn()
    const cards = Array.from(toolsModal.querySelectorAll('.tool-card'));
    const ctAs = Array.from(toolsModal.querySelectorAll('.tool-cta'));

    // helper: собрать текущие выбранные инструменты из DOM
    function collectSelectedTools(rootEl = document) {
        return Array.from((rootEl || document).querySelectorAll('.sources .pill.selected')).map(p => p.dataset.tool);
    }

    // debounced saver: показывает spinner только при реальном сетевом запросе
    const debouncedSave = debounceAsync(async (projectId, tools) => {
        try {
            if (typeof LoadingOverlay !== 'undefined' && LoadingOverlay && typeof LoadingOverlay.show === 'function') {
                LoadingOverlay.show(toolsModal);
            }
            const res = await saveProjectTools(projectId, tools);
            if (res && Array.isArray(res.tools)) {
                markPillsFromList(null, res.tools);
                markCTAsFromList(toolsModal, res.tools);
                saveSelectedTools(_toolsToIds(res.tools), projectId);

                // уведомляем остальную часть приложения, что инструменты проекта обновлены
                try {
                    window.dispatchEvent(new CustomEvent('project-tools-updated', { detail: { projectId, tools: res.tools } }));
                } catch (e) {
                    console.warn('dispatch project-tools-updated failed', e);
                }
            }
        } catch (e) {
            console.warn('saveProjectTools failed', e);
                try {
                    window.dispatchEvent(new CustomEvent('project-tools-update-failed', { detail: { projectId, error: e && (e.message || String(e)) } }));
                } catch(ignore){}
        } finally {
            if (typeof LoadingOverlay !== 'undefined' && LoadingOverlay && typeof LoadingOverlay.hide === 'function') {
                LoadingOverlay.hide(toolsModal);
            }
        }
    }, 600);

    // при открытии модалки подгружаем с сервера инструменты проекта
    if (opener && !opener._wired) {
        opener._wired = true;
        opener.addEventListener('click', async () => {
            const projectId = D.chatApp()?.dataset.projectId || null;
            await loadProjectToolsIntoModal(projectId, toolsModal);

            // открыть модалку и сфокусировать первый CTA
            toolsModal.classList.add('visible','open');
            toolsModal.setAttribute('aria-hidden','false');
            const firstBtn = toolsModal.querySelector('.tool-cta');
            firstBtn?.focus?.();
        });
    }

    // Обработчик кнопок "Подключить" клика / Enter по карточке
    cards.forEach(card => {
        if (card._wired) return;
        card._wired = true;
        card.addEventListener('click', (e) => {
            const btn = e.target.closest('.tool-cta');
            if (btn) return;
            const cta = card.querySelector('.tool-cta');
            if (cta) cta.click();
        });
        card.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                const cta = card.querySelector('.tool-cta');
                if (cta) cta.click();
            }
        });
    });

    // восстановим выбранные pill из localStorage
    const projectId = D.chatApp()?.dataset.projectId || null
    const saved = getSelectedTools(projectId);
    if (Array.isArray(saved) && saved.length) {
        saved.forEach(tid => {
            const p = document.querySelector(`.sources .pill[data-tool="${tid}"]`);
            if (p) {
                p.classList.add('selected');
                p.setAttribute('aria-pressed', 'true');
            }
        });
        markCTAsFromList(toolsModal, saved);
    }

    // обработчик кнопок "Подключить" — переключаем pill, сохраняем локально и на сервер
    ctAs.forEach(btn => {
        if (btn._wired) return;

        btn._wired = true;
        btn.addEventListener('click', async (ev) => {
            ev.stopPropagation();
            const tool = btn.dataset.tool;

            // получим метку (label) из карточки в модалке, если есть
            const card = toolsModal?.querySelector(`.tool-card[data-tool="${tool}"]`);
            const label = card?.querySelector('.tool-title')?.textContent?.trim() || tool;

            // если pill отсутствует — создаём его (чтобы далее toggle работал и чтобы пользователь увидел pill)
            let pill = document.querySelector(`.sources .pill[data-tool="${tool}"]`);
            if (!pill) {
                ensureSourcePill(tool, label);
                pill = document.querySelector(`.sources .pill[data-tool="${tool}"]`);
            }
            if (!pill) {
                console.warn('pill not available even after ensureSourcePill', tool);
                return;
            }

            const projectId = D.chatApp()?.dataset.projectId || null

            // переключаем выбор (selected)
            const nowSelected = pill.classList.toggle('selected');
            if (!nowSelected) {
                if (pill.dataset.dynamic === '1') {
                    removeSourcePill(tool)
                } else {
                    pill.classList.remove('selected');
                    pill.setAttribute('aria-pressed', 'false');
                }
            } else {
                pill.classList.add('selected');
                pill.setAttribute('aria-pressed', 'true');
            }

            // Собираем текущий список (после удаления/добавления)
            const arr = collectSelectedTools();

            // сохраняем локально и обновляем CTA
            saveSelectedTools(Array.from(arr), projectId);
            updateToolCTA(toolsModal, tool, nowSelected);

            // если проект открыт - сохраняем на сервер
            if (projectId) {
                try {
                    if (debouncedSave && typeof debouncedSave.flush === 'function') {
                        await debouncedSave.flush(projectId, arr);
                    } else {
                        debouncedSave(projectId, arr);
                    }
                } catch(e) {
                    console.warn('save on CTA click failed', e);
                }
            }
        });
    });

    // при закрытии модалки — форсируем сохранение
    const closeBtn = toolsModal.querySelector('#toolsCloseBtn');
    if (closeBtn && !closeBtn._wired) {
        closeBtn._wired = true;
        closeBtn.addEventListener('click', async () => {
            const projectId = D.chatApp()?.dataset.projectId || null;
            if (projectId) await debouncedSave.flush(projectId, collectSelectedTools());
            safeCloseToolsModal(toolsModal, opener);
        });
    }
    const tb = toolsModal.querySelector('.tools-backdrop');
    if (tb && !tb._wired) {
        tb._wired = true;
        tb.addEventListener('click', async () => {
            const projectId = D.chatApp()?.dataset.projectId || null;
            if (projectId) await debouncedSave.flush(projectId, collectSelectedTools());
            safeCloseToolsModal(toolsModal, opener);
        });
    }

    // pills click toggle
    if (!_pillsClickWired) {
        _pillsClickWired = true;
        const sourcesEl = document.querySelector('.sources');
        if (sourcesEl) {
            sourcesEl.addEventListener('click', async (e) => {
                const p = e.target.closest('.pill');
                if (!p) return;
                if (p.id === 'openToolsBtn') return;

                const toolId = p.dataset.tool;
                const wasSelected = p.classList.contains('selected');
                const nowSelected = !wasSelected;

                // Если включаем — просто помечаем selected и aria
                if (nowSelected) {
                    p.classList.add('selected');
                    p.setAttribute('aria-pressed', 'true');
                } else {
                    if (p.dataset.dynamic === '1') {
                        p.remove();
                    } else {
                        p.classList.remove('selected');
                        p.setAttribute('aria-pressed', 'false');
                    }
                }
                
                // обновим CTA внутри модалки (если карточка присутствует)
                try { updateToolCTA(toolsModal, toolId, nowSelected); } catch (err) { /* ignore */ }

                // Соберём актуальный список выбранных инструментов (после изменения)
                const cur = collectSelectedTools();
                
                // Сохраним локально (per-project или глобально)
                const projectId = D.chatApp()?.dataset.projectId || null;
                try { saveSelectedTools(cur, projectId); } catch(e) {}

                // Сохраняем на сервер (debounced). При наличии projectId попробуем flush для более быстрой согласованности
                if (projectId) {
                    try {
                        if (debouncedSave && typeof debouncedSave.flush === 'function') {
                            await debouncedSave.flush(projectId, cur);
                        } else {
                            debouncedSave(projectId, cur);
                        }
                    } catch (err) {
                        console.warn('save on pill click failed', err);
                    }
                } else {
                    try {
                        window.dispatchEvent(new CustomEvent('project-tools-updated', { detail: { projectId: null, tools: cur } }));
                    } catch(e) {}
                }
            });
            
            sourcesEl.addEventListener('keydown', (e) => {
                const p = e.target.closest('.pill');
                if (!p) return;
                if (p.id === 'openToolsBtn') return;
                if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    p.click();
                }
            });
        }
    }
}
