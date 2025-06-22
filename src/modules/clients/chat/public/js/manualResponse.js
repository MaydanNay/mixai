let timerInterval = null;

// Функция запуска таймера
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
        } else {
            const minutes = Math.floor(timeLeft / 60000);
            const seconds = Math.floor((timeLeft % 60000) / 1000);
            timerCountdown.textContent = `${minutes}:${seconds < 10 ? '0' : ''}${seconds}`;
        }
    };
    updateTimer();
    timerInterval = setInterval(updateTimer, 1000);
}

document.getElementById("manual-response-btn").addEventListener("click", async () => {
    if (!currentChatId) return;
    const chatInputContainer = document.querySelector(".chat-input-container");
    const manualResponseBtn = document.getElementById("manual-response-btn");
    const timerDiv = document.getElementById("manual-response-timer");
    const timerCountdown = document.getElementById("timer-countdown");

    try {
        const resp = await fetch(`/api/set_manual_response`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ customer_id: currentChatId, agent_id: agentId })
        });
        if (resp.ok) {
            const data = await resp.json();
            showNotification("Режим ручного ответа активирован");

            chatInputContainer.style.display = "flex";
            manualResponseBtn.style.display = "none";
            timerDiv.style.display = "block";

            const expiresAt = new Date(data.expires_at * 1000);
            console.log("Запускаем таймер до:", expiresAt);
            startTimer(expiresAt, chatInputContainer, manualResponseBtn, timerDiv, timerCountdown);
        } else {
            console.error("Ошибка сервера:", resp.status);
            showNotification("Ошибка при активации ручного ответа.");
        }
    } catch (err) {
        console.error("Ошибка при запросе:", err);
        showNotification("Не удалось выполнить запрос к серверу.");
    }
});
