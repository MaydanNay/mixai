document.addEventListener('DOMContentLoaded', () => {
    const timerButton = document.getElementById('timer-button');
    const timerOptions = document.getElementById('timer-options');
    const replyButton = document.getElementById('manual-response-btn');
    const inputContainer = document.querySelector('.chat-input-container');
    const toggleContainer = document.querySelector('.ai-toggle-container');

    // Значение по умолчанию
    let selectedMinutes = 30;

    // Показываем поле ввода и скрываем кнопки
    replyButton.addEventListener('click', () => {
        inputContainer.classList.remove('hidden');
        toggleContainer.classList.add('hidden');
    });

    // Показать/скрыть дропдаун
    timerButton.addEventListener('click', (e) => {
        e.stopPropagation();
        timerOptions.classList.toggle('hidden');
    });

    // Функция склонения времени
    function formatTimeUnit(minutes) {
        const mins = Number(minutes);
        if (mins < 60) {
            if (mins === 1) return '1 минута';
            if (mins >= 2 && mins <= 4) return `${mins} минуты`;
            return `${mins} минут`;
        } else {
            const hours = mins / 60;
            if (hours === 1) return '1 час';
            if (hours >= 2 && hours <= 4) return `${hours} часа`;
            return `${hours} часов`;
        }
    }

    // Обработка выбора времени
    timerOptions.querySelectorAll('li').forEach(option => {
        option.addEventListener('click', (e) => {
            const rawText = e.target.innerText;
            let minutes = parseInt(rawText.replace(/\D/g, ''));
            if (rawText.includes('час')) {
                minutes = minutes * 60;
            }

            selectedMinutes = minutes;
            const displayText = formatTimeUnit(minutes);
            timerButton.innerText = `на ${displayText}`;
            timerOptions.classList.add('hidden');
            console.log(`AI отключён на ${displayText}`);
        });
    });

    // Клик вне дропдауна закрывает его
    document.addEventListener('click', (e) => {
        if (!timerOptions.classList.contains('hidden')) {
            timerOptions.classList.add('hidden');
        }
    });
});

replyButton.addEventListener('click', () => {
    inputContainer.classList.remove('hidden');
    toggleContainer.style.display = 'none'; // Полностью скрываем ai-toggle-container
});
