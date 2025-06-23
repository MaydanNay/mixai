let timerInterval = null;

function startTimer(expiresAt, chatInputContainer, manualResponseBtn, timerDiv, timerCountdown) {
    if (timerInterval) clearInterval(timerInterval);
    
    const updateTimer = () => {
        const now = new Date();
        const timeLeft = expiresAt - now;
        if (timeLeft <= 0) {
            clearInterval(timerInterval);
            timerCountdown.textContent = "0:00";
            chatInputContainer.style.display = "none";
            manualResponseBtn.style.display = "block";
            timerDiv.style.display = "none";
            const toggleContainer = document.querySelector('.ai-toggle-container');
            toggleContainer.style.display = "block";
        } else {
            const minutes = Math.floor(timeLeft / 60000);
            const seconds = Math.floor((timeLeft % 60000) / 1000);
            timerCountdown.textContent = `${minutes}:${seconds < 10 ? '0' : ''}${seconds}`;
        }
    };
    updateTimer();
    timerInterval = setInterval(updateTimer, 1000);
}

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
        console.log("Клик на 'Ответить самому'");
        console.log("currentChatId:", currentChatId, "agentId:", agentId);
        // inputContainer.classList.remove('hidden');
        inputContainer.style.display = 'flex';
        toggleContainer.classList.add('hidden');
        timerDiv.style.display = 'block';
        replyButton.style.display = 'none';
        console.log("toggleContainer классы:", toggleContainer.className);
        
        try {
            const resp = await fetch(`/api/set_manual_response`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    customer_id: currentChatId, 
                    agent_id: agentId,
                    manual_response: true,
                    expires_at: Math.floor((Date.now() + selectedMinutes * 60000) / 1000)
                })
            });
            if (!resp.ok) throw new Error("Ошибка при переключении в ручной режим");

            const data = await resp.json();
            showNotification("Режим ручного ответа активирован");

            console.log("Ответ сервера:", data);
            const expiresAt = new Date(data.expires_at * 1000);
            startTimer(expiresAt, inputContainer, replyButton, timerDiv, timerCountdown);
        } catch (err) {
            console.error("Ошибка:", err);
            
            // Возврат интерфейса в исходное состояние при ошибке
            // inputContainer.classList.add('hidden');
            inputContainer.style.display = 'none';
            toggleContainer.classList.remove('hidden');
            timerDiv.style.display = 'none';
            replyButton.style.display = 'block';
            alert("Не удалось переключиться в ручной режим");
        }
    });
});


// document.getElementById("manual-response-btn").addEventListener("click", async () => {
//     if (!currentChatId) return;
//     const chatInputContainer = document.querySelector(".chat-input-container");
//     const manualResponseBtn = document.getElementById("manual-response-btn");
//     const timerDiv = document.getElementById("manual-response-timer");
//     const timerCountdown = document.getElementById("timer-countdown");

//     try {
//         const resp = await fetch(`/api/set_manual_response`, {
//             method: "POST",
//             headers: { "Content-Type": "application/json" },
//             body: JSON.stringify({ customer_id: currentChatId, agent_id: agentId })
//         });
//         if (resp.ok) {
//             const data = await resp.json();
//             showNotification("Режим ручного ответа активирован");

//             chatInputContainer.style.display = "flex";
//             manualResponseBtn.style.display = "none";
//             timerDiv.style.display = "block";

//             const expiresAt = new Date(data.expires_at * 1000);
//             console.log("Запускаем таймер до:", expiresAt);
//             startTimer(expiresAt, chatInputContainer, manualResponseBtn, timerDiv, timerCountdown);
//         } else {
//             console.error("Ошибка сервера:", resp.status);
//             showNotification("Ошибка при активации ручного ответа.");
//         }
//     } catch (err) {
//         console.error("Ошибка при запросе:", err);
//         showNotification("Не удалось выполнить запрос к серверу.");
//     }
// });
