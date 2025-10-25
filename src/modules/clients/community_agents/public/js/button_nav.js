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

// --- CHOICE MODAL / open flow for "+" button ---
(function(){
    const addPostButton = document.getElementById('addPostBtn');
    const choiceModal = document.getElementById('choiceModal');

    console.log('init choice modal ->', { addPostButton, choiceModal });

    if (!addPostButton || !choiceModal) {
        console.warn('⛔ Не найден addPostButton или choiceModal');
        return;
    }

    // 1) клик на "+": показать choiceModal
    addPostButton.addEventListener('click', (e) => {
        e.preventDefault();
        console.log('✅ Клик по +, открываем choiceModal');
        choiceModal.classList.add('show');
    });

    // 2) закрытие choiceModal при клике по фону
    choiceModal.addEventListener('click', (e) => {
        if (e.target === choiceModal) {
            choiceModal.classList.remove('show');
        }
    });

    // 3) обработка выбора типа поста
    choiceModal.querySelectorAll('.type-item').forEach(item => {
        item.addEventListener('click', (ev) => {
            // предотвратить всплытие если надо
            ev.stopPropagation();

            const type = item.dataset.type || 'other';

            // Пока требование: при клике на "Текст" — открыть модалку ввода текста
            if (type === 'text') {
                choiceModal.classList.remove('show');

                // Установим request_type (если есть select)
                const reqSelect = document.getElementById('request_type');
                if (reqSelect) {
                    // если у вас есть option value="text" — будет поставлено 'text', иначе ставим 'other'
                    reqSelect.value = Array.from(reqSelect.options).some(o => o.value === 'text') ? 'text' : 'other';
                }

                // открыть addPostModal
                if (addPostModal) {
                    addPostModal.classList.add('show');

                    // фокусируем textarea (с небольшой задержкой чтобы resize / observers успели)
                    setTimeout(() => {
                        const ta = addPostModal.querySelector('textarea');
                        if (ta) {
                            try { ta.focus(); } catch(_) {}
                            // триггерим авто-ресайз если он инитится позже
                            try { ta.dispatchEvent(new Event('input')); } catch(_) {}
                        }
                    }, 50);
                }
                return;
            }

            // Для других типов можно либо открывать addPostModal с нужным типом,
            // либо показать сообщение/закрывать выбор — сейчас просто поставим тип и откроем модалку:
            if (type === 'target' || type === 'poll' || type === 'lending' || type === 'custom') {
                // временно: закроем выбор и откроем общую модалку, установив соответствующий request_type если он совпадает
                const reqSelect = document.getElementById('request_type');
                if (reqSelect) {
                    // Попытка поставить ближайшее значение: для target/landing совпадает, для poll/custom оставим other
                    if (type === 'target' && Array.from(reqSelect.options).some(o=>o.value==='target')) reqSelect.value = 'target';
                    else if (type === 'lending' && Array.from(reqSelect.options).some(o=>o.value==='landing')) reqSelect.value = 'landing';
                    else reqSelect.value = 'other';
                }

                choiceModal.classList.remove('show');
                if (addPostModal) {
                    addPostModal.classList.add('show');
                    setTimeout(() => {
                        const ta = addPostModal.querySelector('textarea');
                        if (ta) { try { ta.focus(); } catch(_) {} }
                    }, 50);
                }
                return;
            }

            // fallback
            choiceModal.classList.remove('show');
        });
    });
})();

// --- close handlers for addPostModal (restore if removed) ---
(function(){
    const addPostModal = document.getElementById('addPostModal');
    const closeModalBtn = document.getElementById('closeModal');

    if (!addPostModal) return;

    // кнопка "Отмена"
    if (closeModalBtn) {
        closeModalBtn.addEventListener('click', () => {
            try {
                addPostModal.classList.remove('show');
            } catch(_) {}
            try { if (typeof window.clearAttachmentsPreview === 'function') window.clearAttachmentsPreview(); } catch(_) {}
            try { if (typeof window.cleanupTextareaAutoResize === 'function') window.cleanupTextareaAutoResize(); } catch(_) {}
        });
    }

    // клик по фону модалки — закрыть
    addPostModal.addEventListener('click', (e) => {
        if (e.target === addPostModal) {
            try {
                addPostModal.classList.remove('show');
            } catch(_) {}
            try { if (typeof window.clearAttachmentsPreview === 'function') window.clearAttachmentsPreview(); } catch(_) {}
            try { if (typeof window.cleanupTextareaAutoResize === 'function') window.cleanupTextareaAutoResize(); } catch(_) {}
        }
    });
})();


// const addPostButton = document.querySelector('a[href="/dashboard"]');
// const modal = document.getElementById('addPostModal');
// const closeModal = document.getElementById('closeModal');

// if (addPostButton && modal) {
//     addPostButton.addEventListener('click', (e) => {
//         e.preventDefault(); 
//         modal.classList.add('show');
//     });
// }

// if (closeModal && modal) {
//     try {
//         if (modal && modal._modalClassObserver) {
//             modal._modalClassObserver.disconnect();
//             modal._modalClassObserver = null;
//         }
//     } catch(e) {}

//     closeModal.addEventListener('click', () => {
//         modal.classList.remove('show');
//         if (typeof window.clearAttachmentsPreview === 'function') window.clearAttachmentsPreview();
//         if (typeof window.cleanupTextareaAutoResize === 'function') window.cleanupTextareaAutoResize();
//     });

//     modal.addEventListener('click', (e) => {
//         if (e.target === modal) {
//             modal.classList.remove('show');
//             if (typeof window.clearAttachmentsPreview === 'function') window.clearAttachmentsPreview();
//             if (typeof window.cleanupTextareaAutoResize === 'function') window.cleanupTextareaAutoResize();
//         }
//     });
// }

