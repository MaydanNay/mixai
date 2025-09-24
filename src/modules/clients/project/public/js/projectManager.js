// /project/js/projectManager.js

const TTL = 1000 * 60 * 10;
const MAX_HISTORY_ENTRIES = 200;
const _cache = {
    projectsList: { ts: 0, data: null },
    history: new Map(),
    projectTools: new Map()

};
const _inflight = { 
    projectsList: null, 
    history: new Map(),
    projectTools: new Map()
};

// Нормализация даты и время
function formatSidebarTime(ts) {
    try {
        if (!ts) return '-';
        const d = (ts instanceof Date) ? ts : new Date(ts);
        if (Number.isNaN(d.getTime())) return '-';

        const pad = (n) => String(n).padStart(2, '0');

        const hours = pad(d.getHours());
        const minutes = pad(d.getMinutes());
        const day = pad(d.getDate());
        const month = pad(d.getMonth() + 1);
        const year = String(d.getFullYear()).slice(-2); // 2025 -> "25"

        return `${hours}:${minutes} ${day}.${month}.${year} г.`;
    } catch (e) {
        return '-';
    }
}

export function invalidateHistory(projectId) {
    if (!projectId) return;
    _cache.history.delete(projectId);
}

export function invalidateProjectsList() {
    _cache.projectsList = { ts: 0, data: null };
}

export function broadcastProjectsUpdated() {
  try { localStorage.setItem('projects-updated', Date.now().toString()); } catch(e) {}
}

function _pruneHistoryIfNeeded() {
    try {
        while (_cache.history.size > MAX_HISTORY_ENTRIES) {
            const firstKey = _cache.history.keys().next().value;
            _cache.history.delete(firstKey);
        }
    } catch(e) {}
}

export function addLocalMessageToCache(projectId, message) {
    if (!projectId || !message) return;
    const entry = _cache.history.get(projectId) || { ts: 0, data: [] };
    const arr = Array.isArray(entry.data) ? entry.data.slice() : [];
    arr.push(message);
    _cache.history.set(projectId, { ts: Date.now(), data: arr, lastAccess: Date.now() });
    _pruneHistoryIfNeeded();
}

export function replaceLocalMessageInCache(projectId, idempotencyKey, serverMessage) {
    if (!projectId || !idempotencyKey || !serverMessage) return;

    const entry = _cache.history.get(projectId) || { ts: Date.now(), data: [], lastAccess: Date.now() };
    const arr = Array.isArray(entry.data) ? entry.data.slice() : [];
    const idx = arr.findIndex(m => (m.idempotency_key === idempotencyKey) || (m.idempotencyKey === idempotencyKey));
    if (idx >= 0) {
        const existing = arr[idx] || {};

        // если сервер не вернул created_at — сохраняем локальную метку
        if (!serverMessage.created_at && existing.created_at) {
            serverMessage.created_at = existing.created_at;
        }
        
        const merged = Object.assign({}, existing, serverMessage);
        arr[idx] = merged;
    } else {
        arr.push(serverMessage);
    }
    _cache.history.set(projectId, { ts: Date.now(), data: arr, lastAccess: Date.now() });
}


async function safeFetchJson(url, opts = {}) {
    opts.credentials = opts.credentials || 'same-origin';
    opts.headers = opts.headers || {};
    const res = await fetch(url, opts);
    if (!res.ok) {
        const body = await res.text().catch(() => null);
        const err = new Error(`Fetch ${url} failed: ${res.status}`);
        err.status = res.status;
        err.body = body;
        throw err;
    }
    return res.json().catch(() => null);
}


// Получить tools проекта (использует /project/info)
export async function getProjectTools(projectId) {
    if (!projectId) return [];
    const now = Date.now();
    const entry = _cache.projectTools.get(projectId);
    if (entry && (now - entry.ts) < TTL) return entry.data;

    if (_inflight.projectTools.get(projectId)) {
        return await _inflight.projectTools.get(projectId);
    }

    const p = (async () => {
        try {
            const data = await safeFetchJson(`/project/info/${encodeURIComponent(projectId)}`);
            const tools = Array.isArray(data?.tools) ? data.tools : [];
            _cache.projectTools.set(projectId, { ts: Date.now(), data: tools });
            return tools;
        } catch (e) {
            console.warn('getProjectTools failed', e);
            return [];
        } finally {
            _inflight.projectTools.delete(projectId);
        }
    })();

    _inflight.projectTools.set(projectId, p);
    return await p;
}


// Получить конфиг knowledge для проекта
export async function getProjectKnowledge(projectId) {
    if (!projectId) return { knowledge_mode: null, knowledge_active: [] };
    try {
        const data = await safeFetchJson(`/project/${encodeURIComponent(projectId)}/knowledge`);
        return data;
    } catch (e) {
        console.warn('getProjectKnowledge failed', e);
        return { ok: false };
    }
}


// Сохранить конфиг knowledge
export async function saveProjectKnowledge(projectId, mode, sources) {
    if (!projectId) throw new Error('projectId required');
    try {
        const res = await fetch(`/project/${encodeURIComponent(projectId)}/knowledge`, {
            method: 'POST',
            credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ mode, sources })
        });
        if (!res.ok) {
            const txt = await res.text().catch(() => null);
            throw new Error('saveProjectKnowledge failed ' + res.status + ' ' + (txt||''));
        }
        return await res.json();
    } catch (e) {
        console.error('saveProjectKnowledge', e);
        return null;
    }
}


// Сохранить эмоджи проекта
export async function saveProjectEmojiToServer(projectId, emoji) {
    if (!projectId) throw new Error('projectId required');
    try {
        const res = await fetch(`/project/${encodeURIComponent(projectId)}/emoji`, {
            method: 'POST',
            credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ emoji })
        });
        if (!res.ok) {
            const txt = await res.text().catch(()=>null);
            throw new Error('saveProjectEmojiToServer failed ' + res.status + ' ' + (txt||''));
        }
        return await res.json();
    } catch (e) {
        console.warn('saveProjectEmojiToServer failed', e);
        return null;
    }
}


// Сохранение / обновление инструментов
export async function saveProjectTools(projectId, tools) {
    if (!projectId) throw new Error('projectId required');

    try {
        const res = await fetch(`/project/${encodeURIComponent(projectId)}/tools`, {
            method: 'POST',
            credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ tools })
        });
        if (!res.ok) {
            const txt = await res.text().catch(() => null);
            throw new Error('saveProjectTools failed ' + res.status + ' ' + (txt||''));
        }
        const json = await res.json().catch(() => null);
        const canonical = Array.isArray(json?.tools) ? json.tools : (Array.isArray(tools) ? tools : []);
        _cache.projectTools.set(projectId, { ts: Date.now(), data: canonical });
        return json;
    } catch (e) {
        console.error('saveProjectTools', e);
        return null;
    }
}

// Загрузка списка проектов и рендер в sidebar
export async function loadProjectsList(addSidebarProject, chatsList) {
    const now = Date.now();
    if (_cache.projectsList.data && (now - _cache.projectsList.ts) < TTL) {
        const data = _cache.projectsList.data;
        if (chatsList) chatsList.innerHTML = '';
        for (const p of data) {
            const projectId = p.project_id || p.projectId;
            if (!projectId) continue;
            const projectTitle = p.title || p.project_name || p.projectTitle || 'Без названия';
            const subtitle = p.subtitle || (p.created_at ? formatSidebarTime(p.created_at) : '-');
            const pinned = Boolean(p.pinned);
            addSidebarProject({ projectId, projectTitle, subtitle, select: false, pinned, emoji: (p.emoji || null) }, chatsList);
        }
        return;
    }

    if (_inflight.projectsList) {
        const data = await _inflight.projectsList;
        if (!Array.isArray(data)) return;
        if (chatsList) chatsList.innerHTML = '';
        for (const p of data) {
            const projectId = p.project_id || p.projectId;
            if (!projectId) continue;
            const projectTitle = p.title || p.project_name || p.projectTitle || 'Без названия';
            const subtitle = p.subtitle || (p.created_at ? formatSidebarTime(p.created_at) : '-');
            const pinned = Boolean(p.pinned);
            addSidebarProject({ projectId, projectTitle, subtitle, select: false, pinned, emoji: (p.emoji || null) }, chatsList);
        }
        return;
    }

    _inflight.projectsList = (async () => {
        try {
            const data = await safeFetchJson('/project/list');
            if (!Array.isArray(data)) return [];
            _cache.projectsList = { ts: Date.now(), data };
            return data;
        } finally {
            _inflight.projectsList = null;
        }
    })();

    const data = await _inflight.projectsList;
    if (!Array.isArray(data)) return;
    if (chatsList) chatsList.innerHTML = '';
    for (const p of data) {
        const projectId = p.project_id || p.projectId;
        if (!projectId) continue;

        const projectTitle = p.title || p.project_name || p.projectTitle || 'Без названия';
        const subtitle = p.subtitle || (p.created_at ? formatSidebarTime(p.created_at) : '-');
        const pinned = Boolean(p.pinned);
        addSidebarProject({ projectId, projectTitle, subtitle, select: false, pinned, emoji: (p.emoji || null) }, chatsList);
    }
}


// Получить информацию проекта
export async function getProjectInfo(projectId) {
    if (!projectId) return null;
    
    try {
        const data = await safeFetchJson(`/project/info/${encodeURIComponent(projectId)}`);
        return data;
    } catch (e) {
        console.warn('getProjectInfo failed', e);
        return null;
    }
}


// Загрузка истории проекта
export async function loadHistoryProject(projectId) {
    if (!projectId) return [];
    
    const now = Date.now();
    const entry = _cache.history.get(projectId);
    if (entry && (now - entry.ts) < TTL) return entry.data;

    if (_inflight.history.get(projectId)) {
        return await _inflight.history.get(projectId);
    }

    const p = (async () => {
        try {
            const history = await safeFetchJson(`/project/history/${encodeURIComponent(projectId)}`);
            const arr = Array.isArray(history) ? history : [];
            _cache.history.set(projectId, { ts: Date.now(), data: arr, lastAccess: Date.now()});
            _pruneHistoryIfNeeded();
            return arr;
        } finally {
            _inflight.history.delete(projectId);
        }
    })();

    _inflight.history.set(projectId, p);
    return await p;
}


// Создание проекта
export async function createProjectOnServer({ project_title = '', project_name = '', agent_id = null } = {}) {
    try {
        const data = await safeFetchJson('/project/create', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ project_title, project_name, agent_id })
        });
        return data;
    } catch (e) {
        console.error('createProjectOnServer error', e);
        return null;
    }
}


// Закрепить проект
export async function savePinnedStateToServer(projectId, pinned) {
    try {
        await fetch(`/project/${encodeURIComponent(projectId)}/pin`, {
            method: 'POST',
            credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ pinned })
        });
    } catch (e) { console.warn('savePinnedStateToServer failed', e); }
}


// Удаление проекта
export async function deleteProjectOnServer(projectId) {
    if (!projectId) throw new Error('projectId required');
    try {
        const data = await safeFetchJson(`/project/delete/${encodeURIComponent(projectId)}`, {
            method: 'DELETE',
            headers: { 'Content-Type': 'application/json' }
        });
        return data;
    } catch (e) {
        throw e;
    }
}
