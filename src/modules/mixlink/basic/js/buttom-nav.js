// src/modules/mixlink/basic/js/buttom-nav.js

(function() {
    const nav = document.getElementById('bottomNav');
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