const LoadingOverlay = (function() {
    // Класс для оверлея и спиннера
    const OVERLAY_CLASS = 'loading-overlay';
    const SPINNER_CLASS = 'loading-spinner';

    // 1) массив URL-ов ваших картинок
    const spinnerImages = [
        '/mixlink/basic/images/load_1.svg',
        '/mixlink/basic/images/load_2.svg',
        '/mixlink/basic/images/load_3.svg',
        '/mixlink/basic/images/load_4.svg',
        '/mixlink/basic/images/load_5.svg',
    ];

    // CSS-стилes для оверлея и спиннера
    const styles = `
        .${OVERLAY_CLASS} {
            position: absolute;
            top: 0; 
            left: 0; 
            right: 0; 
            bottom: 0;
            background: rgba(0,0,0,0.4);
            display: flex;
            align-items: center;
            justify-content: center;
            z-index: 9999;
        }
        .${SPINNER_CLASS} {
            width: 70px; 
            height: 70px;
            border: none;
            animation: overlay-spin 1.5s linear infinite;
        }
        @keyframes overlay-spin {
            to { transform: rotate(360deg); }
        }
    `;

    let styleInjected = false;

    function injectStyles() {
        if (styleInjected) return;
        const tag = document.createElement('style');
        tag.textContent = styles;
        document.head.appendChild(tag);
        styleInjected = true;
    }

    return {
        /**
            * Показать оверлей внутри container (по умолчанию — document.body)
            * @param {HTMLElement} container
        */
        show(container = document.body) {
            injectStyles();

            // Сделать родительский контейнер относительным, если он пока static
            const comp = getComputedStyle(container);
            if (comp.position === 'static') {
                container.style.position = 'relative';
            }

            // Если оверлей уже есть — ничего не делать
            if (container.querySelector(`:scope > .${OVERLAY_CLASS}`)) return;

            // Создать оверлей
            const overlay = document.createElement('div');
            overlay.className = OVERLAY_CLASS;

            // Спиннер
            const randIndex = Math.floor(Math.random() * spinnerImages.length);
            const spinner = document.createElement('img');
            spinner.className = SPINNER_CLASS;
            spinner.src = spinnerImages[randIndex];

            overlay.appendChild(spinner);
            container.appendChild(overlay);
        },

        /**
            * Скрыть оверлей в container (по умолчанию — document.body)
            * @param {HTMLElement} container
        */
        hide(container = document.body) {
            const overlay = container.querySelector(`:scope > .${OVERLAY_CLASS}`);
            if (overlay) overlay.remove();
        }
    };
})();
