// /project/js/projectUI.js

// Смена заголовка каждые 3 секунды
(function initRotatingTitle(){
    const questions = [
        "Создадим новый проект?",
        "Хотите начать проект прямо сейчас?",
        "Нужна помощь в планировании проекта?",
        "Создать проект из шаблона?",
        "Хотите связаться с клиентом?",
        "Соберём требования и план действий?"
    ];

    const titleEl = document.querySelector('.center-card .title') || document.querySelector('.title');
    if (!titleEl) return;

    let idx = 0;
    const DURATION = 3000; // ms between switches
    const FADE_MS = 330; // должен быть примерно равен CSS transition

    // установим начальный
    titleEl.textContent = questions[idx];
    titleEl.classList.add('fade-in');
    setTimeout(()=> titleEl.classList.remove('fade-in'), FADE_MS);

    let intervalId = null;
    function showNext(){
        // Анимируем скрытие
        titleEl.classList.remove('fade-in');
        titleEl.classList.add('fade-out');

        setTimeout(()=>{
            // Смена текста
            idx = (idx + 1) % questions.length;
            titleEl.textContent = questions[idx];

            // Анимация появления
            titleEl.classList.remove('fade-out');
            titleEl.classList.add('fade-in');

            // Убрать вспомогательный класс после анимации
            setTimeout(()=> titleEl.classList.remove('fade-in'), FADE_MS);
        }, FADE_MS);
    }

    function startRotation(){
        if (intervalId) return;
        intervalId = setInterval(() => {
            if (document.hidden) return;
            showNext();
        }, DURATION);
    }

    function stopRotation(){
        if (!intervalId) return;
        clearInterval(intervalId);
        intervalId = null;
    }

    // пауза при ховере/фокусе
    titleEl.addEventListener('mouseenter', stopRotation);
    titleEl.addEventListener('mouseleave', startRotation);
    titleEl.addEventListener('focus', stopRotation, true);
    titleEl.addEventListener('blur', startRotation, true);

    // при скрытии страницы — паузим, при возврате — запускаем
    document.addEventListener('visibilitychange', () => {
        if (document.hidden) stopRotation(); else startRotation();
    });

    // стартуем
    startRotation();

    // очистка при unload
    window.addEventListener('beforeunload', stopRotation);
})();