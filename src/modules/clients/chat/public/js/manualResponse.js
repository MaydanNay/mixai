import { fileIcons } from '/chat/js/fileIcons.js';

let timerInterval = null;
let currentChatId = null;
let agentIdGlobal = null;

function setTimerPrefix(isForever) {
    const timerDiv = document.getElementById("manual-response-timer");
    const prefixNode = timerDiv.childNodes[0];
    if (isForever) {
        prefixNode.nodeValue = "AI-агент отключен навсегда";
    } else {
        prefixNode.nodeValue = "AI-агент отключен на: ";
    }
}

export function enableManualMode(chatId, agentId) {
    currentChatId = chatId;
    agentIdGlobal = agentId;
}

async function disableManualMode(updateServer = false) {
    clearInterval(timerInterval);
    timerInterval = null;
    
    const chatInputContainer = document.querySelector(".chat-input-container");
    const manualResponseBtn = document.getElementById("manual-response-btn");
    const timerDiv = document.getElementById("manual-response-timer");
    const toggleContainer = document.querySelector('.ai-toggle-container');
    
    // Обновляем интерфейс
    chatInputContainer.classList.add('hidden');
    toggleContainer.classList.remove('hidden');
    timerDiv.classList.add('hidden');
    manualResponseBtn.classList.remove('hidden');
    
    // Отправляем запрос на ручной ввод
    if (updateServer) {
        try {
            const resp = await fetch(`/api/set_manual_response`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    customer_id: currentChatId,
                    agent_id: agentIdGlobal,
                    manual_response: false
                })
            });
            if (!resp.ok) throw new Error("Ошибка при отключении ручного режима");
            showNotification("AI-агент активирован для этого чата");
        } catch (err) {
            console.error("Ошибка:", err);
            showNotification("Не удалось отключить ручной режим");
        }
    }
}

export function startTimer(expiresAt, chatInputContainer, manualResponseBtn, timerDiv, timerCountdown) {
    if (timerInterval) clearInterval(timerInterval);
    
    const updateTimer = () => {
        const now = new Date();
        const timeLeft = expiresAt - now;
        if (timeLeft <= 0) {
            disableManualMode(true);
        } else {
            const minutes = Math.floor(timeLeft / 60000);
            const seconds = Math.floor((timeLeft % 60000) / 1000);
            timerCountdown.textContent = `${minutes}:${seconds < 10 ? '0' : ''}${seconds}`;
        }
    };
    updateTimer();
    timerInterval = setInterval(updateTimer, 1000);
}

export function stopTimer() {
    if (timerInterval) {
        clearInterval(timerInterval);
        timerInterval = null;
    }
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
        if (minutes === null) {
            return 'навсегда';
        }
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
            if (rawText === 'Навсегда') {
                selectedMinutes = null;
                timerButton.innerText = 'навсегда';
            } else {
                let minutes = parseInt(rawText.replace(/\D/g, ''));
                if (rawText.includes('час')) minutes *= 60;
                selectedMinutes = minutes;
                const displayText = formatTimeUnit(minutes);
                timerButton.innerText = `на ${displayText}`;
            }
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
        timerDiv.classList.remove('hidden');
        replyButton.classList.add('hidden');
        
        try {
            const body = {
                customer_id: currentChatId,
                agent_id: agentIdGlobal,
                manual_response: true
            };
            if (selectedMinutes !== null) {
                body.expires_at = Math.floor((Date.now() + selectedMinutes * 60000) / 1000);
            }

            const resp = await fetch(`/api/set_manual_response`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(body)
            });
            if (!resp.ok) throw new Error("Ошибка при переключении в ручной режим");

            const data = await resp.json();
            showNotification("AI-агент отключен для этого чата");

            console.log("Ответ сервера:", data);
            
            if (data.expires_at) {
                setTimerPrefix(false);
                const expiresAt = new Date(data.expires_at * 1000);
                startTimer(expiresAt, inputContainer, replyButton, timerDiv, timerCountdown);
            } else {
                setTimerPrefix(true);
                timerCountdown.textContent = "";
                stopTimer()
            }
        } catch (err) {
            console.error("Ошибка:", err);
            inputContainer.classList.add('hidden');
            toggleContainer.classList.remove('hidden');
            timerDiv.classList.add('hidden');
            replyButton.classList.remove('hidden');
            showNotification("Не удалось переключиться в ручной режим");
        }
    });
    // Добавляем обработчик для кнопки отключения
    const disableButton = document.getElementById('disable-manual-mode');
    if (disableButton) {
        disableButton.addEventListener('click', () => {
            disableManualMode(true);
        });
    }
});