document.addEventListener('DOMContentLoaded', () => {
    const timerButton = document.getElementById('timer-button');
    const timerOptions = document.getElementById('timer-options');
    const replyButton = document.getElementById('manual-response-btn');
    const inputContainer = document.querySelector('.chat-input-container');
    const toggleContainer = document.querySelector('.ai-toggle-container');
    const timerDiv = document.getElementById("manual-response-timer");
    const timerCountdown = document.getElementById("timer-countdown");

    let selectedMinutes = 30;

    timerButton.addEventListener('click', (e) => {
        e.stopPropagation();
        timerOptions.classList.toggle('hidden');
    });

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

    timerOptions.querySelectorAll('li').forEach(option => {
        option.addEventListener('click', (e) => {
            const rawText = e.target.innerText;
            let minutes = parseInt(rawText.replace(/\D/g, ''));
            if (rawText.includes('час')) minutes *= 60;

            selectedMinutes = minutes;
            const displayText = formatTimeUnit(minutes);
            timerButton.innerText = `на ${displayText}`;
            timerOptions.classList.add('hidden');
        });
    });

    document.addEventListener('click', (e) => {
        if (!timerOptions.classList.contains('hidden')) {
            timerOptions.classList.add('hidden');
        }
    });

    replyButton.addEventListener('click', async () => {
        inputContainer.classList.remove('hidden');
        toggleContainer.classList.add('hidden');
        timerDiv.style.display = 'block';
        replyButton.style.display = 'none';

        try {
            const resp = await fetch(`/api/set_manual_response?customer_id=${currentChatId}&agent_id=${agentId}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    manual_response: true,
                    expires_at: Math.floor((Date.now() + selectedMinutes * 60000) / 1000)
                })
            });
            if (!resp.ok) throw new Error("Ошибка при переключении в ручной режим");

            const data = await resp.json();
            const expiresAt = new Date(data.expires_at * 1000);
            startTimer(expiresAt, inputContainer, replyButton, timerDiv, timerCountdown);
        } catch (err) {
            console.error("Ошибка:", err);
            
            // Возврат интерфейса в исходное состояние при ошибке
            inputContainer.classList.add('hidden');
            toggleContainer.classList.remove('hidden');
            timerDiv.style.display = 'none';
            replyButton.style.display = 'block';
            alert("Не удалось переключиться в ручной режим");
        }
    });
});






// document.addEventListener('DOMContentLoaded', () => {
//     const timerButton = document.getElementById('timer-button');
//     const timerOptions = document.getElementById('timer-options');
//     const replyButton = document.getElementById('manual-response-btn');
//     const inputContainer = document.querySelector('.chat-input-container');
//     const toggleContainer = document.querySelector('.ai-toggle-container');

//     // Значение по умолчанию
//     let selectedMinutes = 30;

//     // Показываем поле ввода и скрываем кнопки
//     replyButton.addEventListener('click', () => {
//         inputContainer.classList.remove('hidden');
//         toggleContainer.classList.add('hidden');
//     });

//     // Показать/скрыть дропдаун
//     timerButton.addEventListener('click', (e) => {
//         e.stopPropagation();
//         timerOptions.classList.toggle('hidden');
//     });

//     // Функция склонения времени
//     function formatTimeUnit(minutes) {
//         const mins = Number(minutes);
//         if (mins < 60) {
//             if (mins === 1) return '1 минута';
//             if (mins >= 2 && mins <= 4) return `${mins} минуты`;
//             return `${mins} минут`;
//         } else {
//             const hours = mins / 60;
//             if (hours === 1) return '1 час';
//             if (hours >= 2 && hours <= 4) return `${hours} часа`;
//             return `${hours} часов`;
//         }
//     }

//     // Обработка выбора времени
//     timerOptions.querySelectorAll('li').forEach(option => {
//         option.addEventListener('click', (e) => {
//             const rawText = e.target.innerText;
//             let minutes = parseInt(rawText.replace(/\D/g, ''));
//             if (rawText.includes('час')) {
//                 minutes = minutes * 60;
//             }

//             selectedMinutes = minutes;
//             const displayText = formatTimeUnit(minutes);
//             timerButton.innerText = `на ${displayText}`;
//             timerOptions.classList.add('hidden');
//             console.log(`AI отключён на ${displayText}`);
//         });
//     });

//     // Клик вне дропдауна закрывает его
//     document.addEventListener('click', (e) => {
//         if (!timerOptions.classList.contains('hidden')) {
//             timerOptions.classList.add('hidden');
//         }
//     });
// });

// replyButton.addEventListener('click', () => {
//     inputContainer.classList.remove('hidden');
//     toggleContainer.style.display = 'none';
// });
