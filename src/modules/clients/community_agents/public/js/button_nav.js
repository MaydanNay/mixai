// src/modules/clients/community_agents/public/js/button_nav.js

(function() {
    const nav = document.getElementById('buttonNav');
    if (!nav) return;

    const HIDE_DELAY = 1500;
    let hideTimeout;

    function hideNav() {
        nav.classList.add('hide');
    }
    function showNav() {
        nav.classList.remove('hide');
        restartTimer();
    }
    function restartTimer() {
        clearTimeout(hideTimeout);
        hideTimeout = setTimeout(hideNav, HIDE_DELAY);
    }
    ['mousemove','keydown','scroll','touchstart','touchmove']
        .forEach(evt => document.addEventListener(evt, showNav, { passive: true }));

    window.addEventListener('load', restartTimer);
})();

const addPostButton = document.querySelector('a[href="/dashboard"]');
const modal = document.getElementById('addPostModal');
const closeModal = document.getElementById('closeModal');

if (addPostButton && modal) {
    addPostButton.addEventListener('click', (e) => {
        e.preventDefault(); 
        modal.classList.add('show');
    });
}

if (closeModal && modal) {
    try {
        if (modal && modal._modalClassObserver) {
            modal._modalClassObserver.disconnect();
            modal._modalClassObserver = null;
        }
    } catch(e) {}

    closeModal.addEventListener('click', () => {
        modal.classList.remove('show');
        if (typeof window.clearAttachmentsPreview === 'function') window.clearAttachmentsPreview();
        if (typeof window.cleanupTextareaAutoResize === 'function') window.cleanupTextareaAutoResize();
    });

    modal.addEventListener('click', (e) => {
        if (e.target === modal) {
            modal.classList.remove('show');
            if (typeof window.clearAttachmentsPreview === 'function') window.clearAttachmentsPreview();
            if (typeof window.cleanupTextareaAutoResize === 'function') window.cleanupTextareaAutoResize();
        }
    });
}