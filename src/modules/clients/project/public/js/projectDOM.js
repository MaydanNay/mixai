// /project/js/projectDOM.js

const _cache = Object.create(null);

export const APP = {
    NAME: 'MixNet',
    DEFAULT_SIDEBAR_W: 260,
    SIDEBAR_COLLAPSE_KEY: 'mixnet_sidebar_collapsed',
};

export const SELECTORS = {
    sidebar: '#sidebar',
    collapseBtn: '#collapseBtn',
    newProjectBtn: '#newProjectBtn',
    chatsList: '#chatsList',
    searchInput: '#searchInput',
    sampleBtn: '#sampleBtn',
    toolsModal: '#toolsModal',
    toolsCloseBtn: '#toolsCloseBtn',
    openToolsBtn: '#openToolsBtn',
    chatModal: '#chatModal',
    chatApp: '#chat-app',
    chatMessages: '#chat-messages',
    messageInput: '#message-input',
    modalSendBtn: '#modalSendBtn',
    projectMeta: '#projectMeta',
    projectBody: '#projectBody',
    modalAgentName: '#modalAgentName',
    modalAgentRole: '#modalAgentRole',
    modalAgentEmoji: '#modalAgentEmoji',
};

// Получить кеш
export function get(selectorName) {
    const sel = SELECTORS[selectorName];
    if (!sel) return null;
    if (!_cache[selectorName]) {
        _cache[selectorName] = document.querySelector(sel) || null;
    }
    return _cache[selectorName];
}

// Обновить / сбросить кеш
export function refresh(selectorName) {
    if (selectorName) {
        delete _cache[selectorName];
        return get(selectorName);
    } else {
        for (const k of Object.keys(_cache)) delete _cache[k];
        return;
    }
}

// Полезные геттеры
export const D = {
    sidebar: () => get('sidebar'),
    collapseBtn: () => get('collapseBtn'),
    newProjectBtn: () => get('newProjectBtn'),
    chatsList: () => get('chatsList'),
    searchInput: () => get('searchInput'),
    sampleBtn: () => get('sampleBtn'),
    toolsModal: () => get('toolsModal'),
    toolsCloseBtn: () => get('toolsCloseBtn'),
    openToolsBtn: () => get('openToolsBtn'),
    chatModal: () => get('chatModal'),
    chatApp: () => get('chatApp'),
    chatMessages: () => get('chatMessages'),
    messageInput: () => get('messageInput'),
    modalSendBtn: () => get('modalSendBtn'),
    projectMeta: () => get('projectMeta'),
    projectBody: () => get('projectBody'),
    modalAgentName: () => get('modalAgentName'),
    modalAgentRole: () => get('modalAgentRole'),
    modalAgentEmoji: () => get('modalAgentEmoji'),
};
